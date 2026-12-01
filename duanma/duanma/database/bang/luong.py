import pandas as pd
from database.kieu_dl import ep_kieu, la_null
from database.bang.phucap_thuongphat import LOAI_CONG, LOAI_TRU
from ham_cac_phuong_thuc import copy_list, in_list

SCHEMA_BANGLUONG = {
    "BANGLUONG": {
        "cols": {"MaLuong": "int", "MaNV": "int", "Thang": "int", "Nam": "int",
                 "TongCong": "float", "TongThuongPhuCap": "float",
                 "TongPhat": "float", "LuongThucNhan": "float"},
        "pk": ["MaLuong"],
        "fk": {"MaNV": ("NHANVIEN", "MaNV")},
        "notnull": ["MaNV", "Thang", "Nam"],
        "unique": [["MaNV", "Thang", "Nam"]],
        "khoang": {"Thang": (1, 12)},
        "derived": ["TongCong", "TongThuongPhuCap", "TongPhat", "LuongThucNhan"],
    },
}


def _dung_ma(v, ma) -> bool:
    """v (một ô MaNV) có bằng ma không; ô null thì False."""
    if la_null(v):
        return False
    return int(v) == ma


def _dung_thang_nam(ngay, thang: int, nam: int) -> bool:
    """Một ô ngày có thuộc tháng/năm đã cho không; ô null thì False."""
    if la_null(ngay):
        return False
    return ngay.month == thang and ngay.year == nam


def tinh_luong(luong, chamcong, nhanvien, phucap) -> pd.DataFrame:
    """TongCong, TongThuongPhuCap, TongPhat, LuongThucNhan cho từng dòng BANGLUONG.

    LuongThucNhan = LuongCoBan * TongCong - TongPhat + TongThuongPhuCap
    (Công NA của dòng chấm công thiếu giờ được bỏ qua; LuongCoBan NA -> LuongThucNhan NA.)
    Lưu ý: dùng LuongCoBan HIỆN TẠI cho mọi tháng.
    """
    # Sao chép bảng lương để không sửa vào bảng của người gọi
    du_lieu = {}
    for c in luong:
        du_lieu[c] = copy_list(luong[c])
    luong_moi = pd.DataFrame(du_lieu)

    # Lấy sẵn các cột ra list để duyệt theo chỉ số
    l_ma = copy_list(luong["MaNV"])
    l_thang = copy_list(luong["Thang"])
    l_nam = copy_list(luong["Nam"])

    cc_ma = copy_list(chamcong["MaNV"])
    cc_ngay = copy_list(chamcong["NgayChamCong"])
    cc_cong = copy_list(chamcong["Cong"])

    pc_ma = copy_list(phucap["MaNV"])
    pc_ngay = copy_list(phucap["NgayApDung"])
    pc_loai = copy_list(phucap["Loai"])
    pc_tien = copy_list(phucap["SoTien"])

    nv_ma = copy_list(nhanvien["MaNV"])
    nv_lcb = copy_list(nhanvien["LuongCoBan"])

    tong_cong, thuong_pc, phat, thuc_nhan = [], [], [], []
    for i in range(len(l_ma)):
        ma = int(l_ma[i])
        thang = int(l_thang[i])
        nam = int(l_nam[i])

        # Tổng công trong tháng (bỏ qua công NA)
        tc = 0.0
        for j in range(len(cc_ma)):
            if _dung_ma(cc_ma[j], ma) and _dung_thang_nam(cc_ngay[j], thang, nam):
                if not la_null(cc_cong[j]):
                    tc = tc + float(cc_cong[j])

        # Tổng thưởng/phụ cấp và tổng phạt trong tháng
        tpc = 0.0
        tp = 0.0
        for j in range(len(pc_ma)):
            if _dung_ma(pc_ma[j], ma) and _dung_thang_nam(pc_ngay[j], thang, nam):
                if not la_null(pc_tien[j]):
                    if in_list(pc_loai[j], LOAI_CONG):
                        tpc = tpc + float(pc_tien[j])
                    if in_list(pc_loai[j], LOAI_TRU):
                        tp = tp + float(pc_tien[j])

        # Lương cơ bản: lấy dòng đầu tiên khớp MaNV
        lcb = None
        for j in range(len(nv_ma)):
            if _dung_ma(nv_ma[j], ma):
                lcb = nv_lcb[j]
                break

        tong_cong.append(round(tc, 4))
        thuong_pc.append(tpc)
        phat.append(tp)
        if la_null(lcb):
            thuc_nhan.append(None)
        else:
            thuc_nhan.append(round(float(lcb) * tc - tp + tpc, 2))

    luong_moi["TongCong"] = tong_cong
    luong_moi["TongThuongPhuCap"] = thuong_pc
    luong_moi["TongPhat"] = phat
    luong_moi["LuongThucNhan"] = thuc_nhan
    return ep_kieu("BANGLUONG", luong_moi)