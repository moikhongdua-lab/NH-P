import pandas as pd
from database.kieu_dl import ep_kieu, parse_time, la_null
from ham_cac_phuong_thuc import split, join, get, copy_list

GIO_CHUAN = 8.0        # 1 công = 8 giờ
HE_SO_TANG_CA = 1.5    # giờ vượt 8h; KHÔNG nhân HeSoCa
GIO_TOI_DA = 16        # làm quá số giờ này một ca => coi là nhập sai, báo lỗi

SCHEMA_CHAMCONG = {
    "BANGCHAMCONG": {
        "cols": {"MaCC": "int", "MaNV": "int", "MaCa": "int",
                 "GioVaoThucTe": "time", "GioRaThucTe": "time",
                 "NgayChamCong": "date", "Cong": "float"},
        "pk": ["MaCC"],
        "fk": {"MaNV": ("NHANVIEN", "MaNV"), "MaCa": ("CALAMVIEC", "MaCa")},
        "notnull": ["MaNV", "MaCa", "NgayChamCong"],   # giờ vào/ra được phép trống (quên chấm)
        "unique": [["MaNV", "MaCa", "NgayChamCong"]],
        "derived": ["Cong"],                            # tự tính, không cho nhập tay
    },
}


def _phut(t: str) -> float:
    phan = split(t, ":")
    so = []
    for x in phan:
        so.append(int(x))
    h = so[0]
    m = so[1]
    s = so[2]
    return h * 60 + m + s / 60


def la_ca_dem(bat_dau, ket_thuc) -> bool:
    """Ca qua đêm: giờ kết thúc nhỏ hơn giờ bắt đầu (vd 19:00 -> 05:00)."""
    bd = parse_time(bat_dau)
    kt = parse_time(ket_thuc)
    if bd is None or kt is None:
        return False
    return _phut(kt) < _phut(bd)


def so_gio_lam(vao, ra, ca_dem: bool = False):
    """Số giờ làm. Thiếu giờ vào/ra -> None.
    Giờ vào = giờ ra, hoặc ra < vào ở ca không phải ca đêm, hoặc quá GIO_TOI_DA -> ValueError."""
    vao = parse_time(vao)
    ra = parse_time(ra)
    if vao is None or ra is None:
        return None
    p_vao = _phut(vao)
    p_ra = _phut(ra)
    if p_ra == p_vao:
        raise ValueError(f"giờ vào và giờ ra trùng nhau ({vao}), cần người kiểm tra lại")
    if p_ra < p_vao:
        if not ca_dem:
            raise ValueError(f"giờ ra {ra} sớm hơn giờ vào {vao} nhưng ca này không phải ca đêm")
        p_ra += 24 * 60
    gio = (p_ra - p_vao) / 60
    if gio > GIO_TOI_DA:
        raise ValueError(f"làm {gio:.1f} giờ (vào {vao}, ra {ra}) vượt {GIO_TOI_DA} giờ, cần kiểm tra lại")
    return gio


def tinh_cong(vao, ra, he_so, ca_dem: bool = False):
    """giờ <= 8: giờ/8 * HeSoCa;  giờ > 8: 1*HeSoCa + (giờ-8)/8 * 1.5."""
    gio = so_gio_lam(vao, ra, ca_dem)
    if gio is None or la_null(he_so):
        return None
    he_so = float(he_so)
    if gio <= GIO_CHUAN:
        return round(gio / GIO_CHUAN * he_so, 4)
    return round(he_so + (gio - GIO_CHUAN) / GIO_CHUAN * HE_SO_TANG_CA, 4)


def cap_nhat_cong(chamcong: pd.DataFrame, calamviec: pd.DataFrame) -> pd.DataFrame:
    """Tính lại cột Cong cho toàn bộ BANGCHAMCONG. Gom hết lỗi giờ rồi báo một lần."""
    # Tra cứu ca: MaCa -> (HeSoCa, có phải ca đêm không)
    ca_ma = copy_list(calamviec["MaCa"])
    ca_hs = copy_list(calamviec["HeSoCa"])
    ca_bd = copy_list(calamviec["GioBatDau"])
    ca_kt = copy_list(calamviec["GioKetThuc"])
    ca = {}
    for i in range(len(ca_ma)):
        ca[int(ca_ma[i])] = (ca_hs[i], la_ca_dem(ca_bd[i], ca_kt[i]))

    # Sao chép bảng chấm công để không sửa vào bảng của người gọi
    du_lieu = {}
    for c in chamcong:
        du_lieu[c] = copy_list(chamcong[c])
    chamcong_moi = pd.DataFrame(du_lieu)

    cc_ma_cc = copy_list(chamcong["MaCC"])
    cc_vao = copy_list(chamcong["GioVaoThucTe"])
    cc_ra = copy_list(chamcong["GioRaThucTe"])
    cc_ma_ca = copy_list(chamcong["MaCa"])
    cc_ngay = copy_list(chamcong["NgayChamCong"])

    cong = []
    loi = []
    for i in range(len(cc_ma_cc)):
        he_so, dem = get(ca, int(cc_ma_ca[i]), (None, False))
        try:
            cong.append(tinh_cong(cc_vao[i], cc_ra[i], he_so, dem))
        except ValueError as e:
            loi.append(f"  chấm công MaCC={cc_ma_cc[i]} (ngày {str(cc_ngay[i])[:10]}): {e}")
            cong.append(None)
    if len(loi) > 0:
        raise ValueError("Giờ chấm công không hợp lệ:\n" + join("\n", loi))
    chamcong_moi["Cong"] = cong
    return ep_kieu("BANGCHAMCONG", chamcong_moi)