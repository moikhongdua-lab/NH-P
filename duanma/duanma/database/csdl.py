"""Nơi dựng và giữ các bảng. Mọi bảng là pandas.DataFrame trong self.bang.

Dữ liệu được lưu thành file CSV cạnh file mã nguồn của bảng (database/bang/<tên>.csv).
Mọi thao tác ghi (them / sua / xoa / tao_luong_thang) chạy như một giao dịch:
lỗi ở đâu thì trả bảng về trạng thái cũ và KHÔNG ghi CSV; thành công mới ghi.

File này chỉ import pandas và các file trong dự án (không còn os, datetime...).
Mọi kiểm tra / tính toán chạy trên list thường bằng for / while / if.
pandas chỉ còn dùng ở: pd.DataFrame(...) để dựng bảng, .tolist() để lấy cột ra list,
pd.read_csv / .to_csv để đọc ghi CSV, pd.Timestamp.today() để biết tháng hiện tại
(và .to_dict("records") nếu người gọi đưa vào một DataFrame).
"""
import pandas as pd

from database.schema import SCHEMA
from database.kieu_dl import ep_kieu, tao_bang_rong, la_null, ep_gia_tri
from database.map_dulieu.map import tao_data_map, tim_ket_noi
from database.bang.chamcong import cap_nhat_cong
from database.bang.luong import tinh_luong
from hamtinhtoan.co_ban import do_dai, so_hang
from ham_cac_phuong_thuc import enumerate_, isinstance_, _upper, _casefold

TEN_FILE = {"PHONGBAN": "phongban", "NHANVIEN": "nhanvien", "CALAMVIEC": "calamviec",
            "BANGCHAMCONG": "chamcong", "PHUCAP_THUONGPHAT": "phucap_thuongphat", "BANGLUONG": "luong"}


# ------------------------------------------------------------------ hàm phụ (không dùng thư viện)
def _thu_muc_cua(duong_dan):
    """Thư mục chứa file `duong_dan` (cắt tại dấu / hoặc \\ cuối cùng)."""
    i = do_dai(duong_dan) - 1
    while i >= 0:
        if duong_dan[i] == "/" or duong_dan[i] == "\\":
            return duong_dan[:i]
        i -= 1
    return "."


def _noi_duong_dan(thu_muc, ten_file):
    n = do_dai(thu_muc)
    if n > 0 and (thu_muc[n - 1] == "/" or thu_muc[n - 1] == "\\"):
        return thu_muc + ten_file
    return thu_muc + "/" + ten_file


THU_MUC = _noi_duong_dan(_thu_muc_cua(__file__), "bang")


def _lay(d, khoa, mac_dinh):
    """d[khoa] nếu có, không thì mac_dinh."""
    if khoa in d:
        return d[khoa]
    return mac_dinh


def _noi_loi(ds_loi):
    kq = ""
    for l in ds_loi:
        kq += "\n" + l
    return kq


def _doc_van_ban(duong_dan):
    """Nội dung file (nguyên văn), hoặc None nếu file chưa có."""
    try:
        with open(duong_dan, "r", encoding="utf-8-sig", newline="") as f:
            return f.read()
    except FileNotFoundError:
        return None


def _ghi_van_ban(duong_dan, noi_dung):
    with open(duong_dan, "w", encoding="utf-8-sig", newline="") as f:
        f.write(noi_dung)


def _khoa_dong(ml, cols, i):
    """Bộ giá trị của các cột `cols` ở dòng i; None nếu có ô trống (khóa có ô trống không tính là trùng)."""
    khoa = []
    for c in cols:
        v = ml[c][i]
        if la_null(v):
            return None
        khoa.append(v)
    return khoa


def _them_cay(cay, khoa):
    """Ghi một bộ khóa vào cây dict lồng nhau (thay cho set các tuple)."""
    nut = cay
    for v in khoa:
        if v not in nut:
            nut[v] = {}
        nut = nut[v]


def _co_trong_cay(cay, khoa):
    nut = cay
    for v in khoa:
        if v not in nut:
            return False
        nut = nut[v]
    return True


def giao_dich(ham):
    """Chụp trạng thái -> chạy -> ghi CSV. Lỗi ở bất kỳ bước nào thì trả bảng về như cũ."""
    def boc(self, *a, **kw):
        if self._dang_chay:                 # hàm giao dịch gọi hàm giao dịch khác: chỉ giao dịch ngoài cùng ghi CSV
            return ham(self, *a, **kw)
        chup = {}
        for k in self.bang:
            chup[k] = self.bang[k]          # bảng không bao giờ bị sửa tại chỗ nên chụp tham chiếu là đủ
        self._dang_chay = True
        try:
            kq = ham(self, *a, **kw)
            self.luu()
            return kq
        except Exception:
            self.bang = chup
            raise
        finally:
            self._dang_chay = False
    boc.__name__ = ham.__name__
    return boc


class CSDL:
    def __init__(self, thu_muc=None):
        self.thu_muc = thu_muc if thu_muc else THU_MUC
        self.bang = {}
        for ten in SCHEMA:
            self.bang[ten] = tao_bang_rong(ten)
        self.dm = tao_data_map()          # data map: đường kết nối giữa các bảng
        self._dang_chay = False
        self.doc()

    # ---------- lưu / đọc CSV ----------
    def _csv(self, ten: str) -> str:
        return _noi_duong_dan(self.thu_muc, TEN_FILE[ten] + ".csv")

    def luu(self) -> None:
        """Ghi 6 file CSV. Không có os.replace nên tự bảo vệ: nhớ nội dung cũ, ghi hỏng giữa chừng thì ghi lại bản cũ.
        (Thư mục lưu phải có sẵn.)"""
        cu = {}
        for ten in self.bang:
            cu[ten] = _doc_van_ban(self._csv(ten))
        da_thu = []                                   # các bảng đã (hoặc đang) ghi
        try:
            for ten in self.bang:
                da_thu.append(ten)
                self.bang[ten].to_csv(self._csv(ten), index=False, encoding="utf-8-sig")
        except Exception:
            for ten in da_thu:
                try:
                    if cu[ten] is None:               # file chưa từng có: trả về file chỉ có dòng tiêu đề
                        tao_bang_rong(ten).to_csv(self._csv(ten), index=False, encoding="utf-8-sig")
                    else:
                        _ghi_van_ban(self._csv(ten), cu[ten])
                except Exception:
                    pass
            raise

    def doc(self) -> None:
        for ten in SCHEMA:
            try:
                df = pd.read_csv(self._csv(ten), dtype=str, keep_default_na=False, encoding="utf-8-sig")
            except FileNotFoundError:
                continue
            if so_hang(df) > 0:
                self.bang[ten] = ep_kieu(ten, df)
        self.tinh_lai()

    # ---------- truy cập ----------
    def _ten(self, ten: str) -> str:
        ten = _upper(ten)
        if ten not in self.bang:
            ds_ten = ""
            for k in self.bang:
                if ds_ten:
                    ds_ten += ", "
                ds_ten += k
            raise KeyError(f"Không có bảng {ten}. Các bảng: {ds_ten}")
        return ten

    def lay_bang(self, ten: str) -> pd.DataFrame:
        return self.bang[self._ten(ten)]

    def __getitem__(self, ten: str) -> pd.DataFrame:      # để dùng db["NHANVIEN"] như trước
        return self.lay_bang(ten)

    def _doc_bang(self, ten: str) -> dict:
        """Bảng -> dict các list {cột: [giá trị...]} (bản sao, sửa thoải mái)."""
        kq = {}
        for c in SCHEMA[ten]["cols"]:
            kq[c] = self.bang[ten][c].tolist()
        return kq

    @staticmethod
    def _dung_bang(ten: str, ml: dict) -> pd.DataFrame:
        """dict các list -> DataFrame đúng kiểu schema."""
        return ep_kieu(ten, pd.DataFrame(ml))

    # ---------- thêm ----------
    @giao_dich
    def them(self, ten: str, du_lieu) -> None:
        """Thêm 1 dòng (dict) hoặc nhiều dòng (list các dict). Lỗi ở bất kỳ dòng nào thì không thêm gì cả."""
        ten = self._ten(ten)
        s = SCHEMA[ten]
        if isinstance_(du_lieu, pd.DataFrame):
            du_lieu = du_lieu.to_dict("records")
        if isinstance_(du_lieu, dict):
            du_lieu = [du_lieu]

        la = []                                       # cột không có trong schema
        for dong in du_lieu:
            if not isinstance_(dong, dict):
                raise ValueError(f"{ten}: mỗi dòng phải là một dict {{cột: giá trị}}")
            for c in dong:
                if c not in s["cols"] and c not in la:
                    la.append(c)
        if do_dai(la) > 0:
            raise ValueError(f"{ten}: cột không có trong schema: {la}")

        tu_tinh = _lay(s, "derived", [])
        nhap = {}                                     # cột tự tính bị bỏ qua nếu người dùng nhập
        for c in s["cols"]:
            if c in tu_tinh:
                continue
            nhap[c] = []
            for dong in du_lieu:
                if c in dong:
                    nhap[c].append(dong[c])
                else:
                    nhap[c].append(None)

        moi = self._dung_bang(ten, nhap)              # ép kiểu (báo lỗi kiểu dữ liệu ở đây)
        ml = {}
        for c in s["cols"]:
            ml[c] = moi[c].tolist()
        self._pk_tu_dong(ten, ml)
        self._kiem_tra(ten, ml)

        ghep = self._doc_bang(ten)                    # bảng cũ + các dòng mới
        for c in ml:
            for v in ml[c]:
                ghep[c].append(v)
        self.bang[ten] = self._dung_bang(ten, ghep)
        self.tinh_lai()
        if ten == "NHANVIEN":                         # nhân viên mới -> có ngay dòng lương tháng hiện tại
            thang, nam = self.thang_hien_tai()
            self.tao_luong_thang(thang, nam)

    @staticmethod
    def thang_hien_tai():
        h = pd.Timestamp.today()
        return h.month, h.year

    def _pk_tu_dong(self, ten: str, ml: dict) -> None:
        """pk số nguyên đơn bị bỏ trống thì tự cấp (lớn nhất hiện có + 1)."""
        pk = SCHEMA[ten]["pk"]
        if do_dai(pk) != 1 or SCHEMA[ten]["cols"][pk[0]] != "int":
            return
        cot = pk[0]
        lon_nhat = None
        for v in self.bang[ten][cot].tolist() + ml[cot]:
            if not la_null(v):
                if lon_nhat is None or v > lon_nhat:
                    lon_nhat = v
        tiep = 0
        if lon_nhat is not None:
            tiep = lon_nhat
        i = 0
        n = do_dai(ml[cot])
        while i < n:
            if la_null(ml[cot][i]):
                tiep += 1
                ml[cot][i] = tiep
            i += 1

    # ---------- kiểm tra ràng buộc (trên list) ----------
    def _kiem_tra(self, ten: str, ml: dict, cu: dict = None, hanh_dong: str = "thêm") -> None:
        """ml: dict các list đã ép kiểu (sẽ được chuẩn hóa tại chỗ, vd 'nam' -> 'Nam').
        cu: các dòng đã có để so trùng (None = bảng hiện tại; {} = không có dòng nào)."""
        s = SCHEMA[ten]
        loi = []
        if cu is None:
            cu = self._doc_bang(ten)
        n = so_hang(ml)

        cot_kt = []
        for c in s["pk"]:
            if c not in cot_kt:
                cot_kt.append(c)
        for c in _lay(s, "notnull", []):
            if c not in cot_kt:
                cot_kt.append(c)
        for cot in cot_kt:
            i = 0
            while i < n:
                if la_null(ml[cot][i]):
                    loi.append(f"  dòng {i}: cột {cot} không được để trống")
                i += 1

        kiem = _lay(s, "check", {})
        for cot in kiem:
            cho_phep = kiem[cot]
            ban_do = {}
            for x in cho_phep:
                ban_do[_casefold(x)] = x
            i = 0
            while i < n:
                gt = ml[cot][i]
                if not la_null(gt):
                    if _casefold(gt) in ban_do:
                        ml[cot][i] = ban_do[_casefold(gt)]
                    else:
                        loi.append(f"  dòng {i}: {cot}={gt!r} không hợp lệ, chỉ nhận {cho_phep}")
                i += 1

        khoang = _lay(s, "khoang", {})
        for cot in khoang:
            lo, hi = khoang[cot]
            i = 0
            while i < n:
                v = ml[cot][i]
                if not la_null(v):
                    if (lo is not None and v < lo) or (hi is not None and v > hi):
                        loi.append(f"  dòng {i}: {cot}={v} ngoài khoảng [{lo}, {hi}]")
                i += 1

        bo_cot_kt = [(s["pk"], "khóa chính")]
        for u in _lay(s, "unique", []):
            bo_cot_kt.append((u, "unique"))
        for bo_cot, nhan in bo_cot_kt:
            for i in self._tim_trung(cu, ml, bo_cot):
                loi.append(f"  dòng {i}: trùng {nhan} {bo_cot}")

        for cot in s["fk"]:
            bang_cha, cot_cha = s["fk"][cot]
            cha = {}
            for x in self.bang[bang_cha][cot_cha].tolist():
                if not la_null(x):
                    cha[x] = True
            i = 0
            while i < n:
                v = ml[cot][i]
                if not la_null(v) and v not in cha:
                    loi.append(f"  dòng {i}: {cot}={v} không có trong {bang_cha}.{cot_cha}")
                i += 1

        if do_dai(loi) > 0:
            if hanh_dong == "thêm":
                raise ValueError(f"Không thêm được vào {ten}:" + _noi_loi(loi))
            raise ValueError(f"Không {hanh_dong} được {ten}:" + _noi_loi(loi))

    @staticmethod
    def _tim_trung(cu: dict, moi: dict, cols: list) -> list:
        """Chỉ số các dòng của `moi` trùng với `cu` hoặc trùng nhau (so theo bộ cột `cols`)."""
        da_co = {}
        i = 0
        n_cu = so_hang(cu)
        while i < n_cu:
            khoa = _khoa_dong(cu, cols, i)
            if khoa is not None:
                _them_cay(da_co, khoa)
            i += 1
        thay = {}
        trung = []
        i = 0
        n = so_hang(moi)
        while i < n:
            khoa = _khoa_dong(moi, cols, i)
            if khoa is not None:
                if _co_trong_cay(da_co, khoa) or _co_trong_cay(thay, khoa):
                    trung.append(i)
                _them_cay(thay, khoa)
            i += 1
        return trung

    # ---------- tính toán tự động ----------
    def tinh_lai(self) -> None:
        b = self.bang
        b["BANGCHAMCONG"] = cap_nhat_cong(b["BANGCHAMCONG"], b["CALAMVIEC"])
        b["BANGLUONG"] = tinh_luong(b["BANGLUONG"], b["BANGCHAMCONG"], b["NHANVIEN"], b["PHUCAP_THUONGPHAT"])

    @giao_dich
    def tao_luong_thang(self, thang: int, nam: int) -> None:
        """Tạo dòng lương tháng này cho mọi nhân viên chưa có (số liệu tự tính)."""
        luong = self._doc_bang("BANGLUONG")
        da_co = {}
        i = 0
        n = so_hang(luong)
        while i < n:
            if luong["Thang"][i] == thang and luong["Nam"][i] == nam:
                da_co[luong["MaNV"][i]] = True
            i += 1
        ds = []
        for ma in self.bang["NHANVIEN"]["MaNV"].tolist():
            if ma not in da_co:
                ds.append({"MaNV": ma, "Thang": thang, "Nam": nam})
        if do_dai(ds) > 0:
            self.them("BANGLUONG", ds)

    # ---------- sửa ----------
    @giao_dich
    def sua(self, ten: str, cot_dich: str, gia_tri_moi, cot_loc: str, gia_tri_loc, bang_loc: str = None) -> int:
        """Sửa `cot_dich` của `ten` thành gia_tri_moi, ở các dòng có `cot_loc` = gia_tri_loc.
        `cot_loc` có thể ở bảng khác nếu hai bảng nối trực tiếp bằng FK. Trả về số dòng sửa."""
        ten = self._ten(ten)
        bang_loc = self._ten(bang_loc) if bang_loc else ten
        s = SCHEMA[ten]
        for c in _lay(s, "derived", []):
            if c == cot_dich:
                raise ValueError(f"Cột {cot_dich} là cột tự tính, không sửa tay được")

        gt_loc = ep_gia_tri(SCHEMA[bang_loc]["cols"][cot_loc], gia_tri_loc, cot_loc)
        if gt_loc is None:
            raise ValueError("Giá trị điều kiện không được để trống")
        cot_loc_ds = self.bang[bang_loc][cot_loc].tolist()
        khop = []
        for i, v in enumerate_(cot_loc_ds):
            if not la_null(v) and v == gt_loc:
                khop.append(i)

        if bang_loc == ten:
            dong_sua = khop
        else:                                         # nối qua FK: lấy khóa của các dòng khớp
            noi = tim_ket_noi(self.dm, ten, bang_loc)
            if noi is None:
                raise ValueError(f"Hai bảng {ten} và {bang_loc} không nối với nhau bằng khóa ngoại")
            cot_a, cot_b = noi
            khoa_b = self.bang[bang_loc][cot_b].tolist()
            khoa = {}
            for i in khop:
                khoa[khoa_b[i]] = True
            dong_sua = []
            for i, v in enumerate_(self.bang[ten][cot_a].tolist()):
                if not la_null(v) and v in khoa:
                    dong_sua.append(i)
        if do_dai(dong_sua) == 0:
            raise ValueError(f"Không có dòng nào thỏa điều kiện {bang_loc}.{cot_loc} = {gia_tri_loc!r}")

        gt_moi = ep_gia_tri(s["cols"][cot_dich], gia_tri_moi, cot_dich)
        ml = self._doc_bang(ten)
        gia_tri = ml[cot_dich]
        khoa_cu = {}
        for i in dong_sua:
            if not la_null(gia_tri[i]) and gia_tri[i] != gt_moi:
                khoa_cu[gia_tri[i]] = True
            gia_tri[i] = gt_moi
        self._kiem_tra(ten, ml, cu={}, hanh_dong="sửa")        # kiểm tra lại cả bảng sau khi sửa
        loi = self._kiem_con(ten, cot_dich, khoa_cu)
        if do_dai(loi) > 0:
            raise ValueError(f"Không sửa được {ten}.{cot_dich} vì đang được bảng khác tham chiếu:" + _noi_loi(loi))
        self.bang[ten] = self._dung_bang(ten, ml)
        self.tinh_lai()
        return do_dai(dong_sua)

    # ---------- xóa ----------
    @giao_dich
    def xoa(self, gia_tri=None, cot: str = None, bang: str = None) -> dict:
        """Xóa dòng. Cần ít nhất 1 trong 3 (giá trị, cột, bảng):
          giá trị + cột + bảng : xóa dòng của bảng có cột = giá trị
          giá trị + bảng       : xóa dòng của bảng có BẤT KỲ cột nào = giá trị
          giá trị + cột        : xóa dòng có cột = giá trị ở MỌI bảng có cột đó
          chỉ giá trị          : xóa dòng có bất kỳ ô nào = giá trị ở mọi bảng
          chỉ bảng             : xóa toàn bộ dòng của bảng
        Xóa nhân viên thì xóa luôn dòng lương của họ. Dòng cha còn dòng con tham chiếu thì bị chặn.
        Trả về {bảng: số dòng đã xóa}."""
        bang = self._ten(bang) if bang else None
        co_gt = not la_null(gia_tri)
        if not co_gt and cot is None and bang is None:
            raise ValueError("Cần ít nhất một trong ba: giá trị, cột, bảng")
        if not co_gt and cot is not None:
            raise ValueError("Chưa hỗ trợ xóa theo cột mà không có giá trị. Hãy thêm giá trị cần xóa.")

        xoa_idx = {}                                  # {bảng: {chỉ số dòng cần xóa: True}}
        if not co_gt:                                 # chỉ bảng: xóa hết
            n = so_hang(self.bang[bang])
            if n > 0:
                tat_ca = {}
                i = 0
                while i < n:
                    tat_ca[i] = True
                    i += 1
                xoa_idx[bang] = tat_ca
        else:
            ds_bang = []
            if bang:
                ds_bang.append(bang)
            else:
                for b in self.bang:
                    ds_bang.append(b)
            for b in ds_bang:
                cols = SCHEMA[b]["cols"]
                if cot is not None and cot not in cols:
                    if bang:
                        raise ValueError(f"Bảng {b} không có cột {cot}")
                    continue
                dong = {}
                ds_cot = []
                if cot:
                    ds_cot.append(cot)
                else:
                    for c in cols:
                        ds_cot.append(c)
                for c in ds_cot:
                    try:
                        gt = ep_gia_tri(cols[c], gia_tri, c)
                    except ValueError:
                        if cot:
                            raise
                        continue                      # tìm khắp nơi: cột khác kiểu thì bỏ qua
                    for i, v in enumerate_(self.bang[b][c].tolist()):
                        if not la_null(v) and v == gt:
                            dong[i] = True
                if do_dai(dong) > 0:
                    xoa_idx[b] = dong
        if do_dai(xoa_idx) == 0:
            raise ValueError("Không có dòng nào khớp để xóa")

        if "NHANVIEN" in xoa_idx:                     # xóa nhân viên -> xóa luôn dòng lương của họ
            ds_ma = self.bang["NHANVIEN"]["MaNV"].tolist()
            ma = {}
            for i in xoa_idx["NHANVIEN"]:
                ma[ds_ma[i]] = True
            for i, v in enumerate_(self.bang["BANGLUONG"]["MaNV"].tolist()):
                if not la_null(v) and v in ma:
                    if "BANGLUONG" not in xoa_idx:
                        xoa_idx["BANGLUONG"] = {}
                    xoa_idx["BANGLUONG"][i] = True

        loi = []                                      # chặn xóa dòng cha còn dòng con
        for b in xoa_idx:
            ds_cot_cha = []
            for k in self.dm["ket_noi"]:
                if k[2] == b and k[3] not in ds_cot_cha:
                    ds_cot_cha.append(k[3])
            for cot_cha in ds_cot_cha:
                gia_tri_cha = self.bang[b][cot_cha].tolist()
                khoa = {}
                for i in xoa_idx[b]:
                    if not la_null(gia_tri_cha[i]):
                        khoa[gia_tri_cha[i]] = True
                for l in self._kiem_con(b, cot_cha, khoa, bo_qua=xoa_idx):
                    loi.append(l)
        if do_dai(loi) > 0:
            raise ValueError("Không xóa được vì còn dữ liệu đang tham chiếu tới:" + _noi_loi(loi))

        kq = {}
        for b in xoa_idx:
            ml = self._doc_bang(b)
            con_lai = {}
            for c in ml:
                con_lai[c] = []
            i = 0
            n = so_hang(ml)
            while i < n:
                if i not in xoa_idx[b]:
                    for c in ml:
                        con_lai[c].append(ml[c][i])
                i += 1
            self.bang[b] = self._dung_bang(b, con_lai)
            kq[b] = do_dai(xoa_idx[b])
        self.tinh_lai()
        return kq

    def _kiem_con(self, cha: str, cot_cha: str, khoa: dict, bo_qua: dict = None) -> list:
        """Các bảng con còn dòng tham chiếu tới `khoa` của cha.cot_cha (không tính dòng sắp bị xóa)."""
        loi = []
        for t in SCHEMA:
            s = SCHEMA[t]
            for cot in s["fk"]:
                b, c = s["fk"][cot]
                if b == cha and c == cot_cha:
                    bo = {}
                    if bo_qua is not None and t in bo_qua:
                        bo = bo_qua[t]
                    dem = 0
                    for i, v in enumerate_(self.bang[t][cot].tolist()):
                        if i not in bo and not la_null(v) and v in khoa:
                            dem += 1
                    if dem > 0:
                        loi.append(f"  bảng {t} còn {dem} dòng tham chiếu tới {cha}.{cot_cha}")
        return loi