def isspace(ch):
    """ kiểm tra một ký tự có phải khoảng trắng."""
    if ch == " ":
        return True
    if ch == "\t":
        return True
    if ch == "\n":
        return True
    if ch == "\r":
        return True
    if ch == "\f":
        return True
    if ch == "\v":
        return True
    return False


def strip(s):
    """ bỏ khoảng trắng ở cả hai đầu."""
    n = len(s)
    # tìm vị trí ký tự KHÔNG-trắng đầu tiên
    dau = n
    for i in range(n):
        if not isspace(s[i]):
            dau = i
            break
    # tìm vị trí sau ký tự KHÔNG-trắng cuối cùng
    cuoi = 0
    for i in range(n - 1, -1, -1):
        if not isspace(s[i]):
            cuoi = i + 1
            break
    if dau >= cuoi:
        return ""
    return s[dau:cuoi]


def lstrip(s):
    """bỏ khoảng trắng ở đầu trái."""
    n = len(s)
    dau = n
    for i in range(n):
        if not isspace(s[i]):
            dau = i
            break
    return s[dau:]


def find(s, chuoi_con, bat_dau=0):
    """ trả vị trí đầu tiên hoặc -1 nếu không thấy."""
    n = len(s)
    m = len(chuoi_con)
    if m == 0:
        if bat_dau <= n:
            return bat_dau
        return -1
    for i in range(bat_dau, n - m + 1):
        if s[i:i + m] == chuoi_con:
            return i
    return -1


def startswith(s, tien_to):
    """ kiểm tra s có bắt đầu bằng tien_to không."""
    if len(tien_to) > len(s):
        return False
    for i in range(len(tien_to)):
        if s[i] != tien_to[i]:
            return False
    return True

def enumerate_(ds):
    kq = []
    i = 0
    for v in ds:
        cap = (i, v)
        kq = kq + [cap]
        i = i + 1
    return kq
    # hamtinhtoan/co_ban.py — thêm vào cuối file

def isinstance_(obj, lop):
    """Kiểm tra kiểu dữ liệu, hỗ trợ một lớp hoặc tuple các lớp."""
    hang_ke_thua = type(obj).__mro__
    if type(lop) is tuple:
        for lop_con in lop:
            for i in range(len(hang_ke_thua)):
                if hang_ke_thua[i] is lop_con:
                    return True
        return False
    for i in range(len(hang_ke_thua)):
        if hang_ke_thua[i] is lop:
            return True
    return False
    
def _casefold(s):
    kq = ""
    for ch in s:
        if 65 <= ord(ch) <= 90:  # 'A' to 'Z'
            kq += chr(ord(ch) + 32)
        else:
            kq += ch
    return kq

def _la_mau_gio(s: str) -> bool:
    phan = s.split(":")
    if len(phan) not in (2, 3):
        return False
    for p in phan:
        if not p.isdigit():
            return False
    return True


def _upper(s):
    kq = ""
    for ch in s:
        if 97 <= ord(ch) <= 122:
            kq += chr(ord(ch) - 32)
        else:
            kq += ch
    return kq

def contains(s, chuoi_con):
    """Thay cho 'chuoi_con in s' (kiểm tra chuỗi con)."""
    return find(s, chuoi_con) != -1


def split(s, sep, maxsplit=-1):
    """Tách chuỗi theo sep. maxsplit < 0 nghĩa là tách hết."""
    m = len(sep)
    if m == 0:
        raise ValueError("separator rỗng")
    kq = []
    vt = 0
    dem = 0
    while maxsplit < 0 or dem < maxsplit:
        p = find(s, sep, vt)
        if p == -1:
            break
        kq.append(s[vt:p])
        vt = p + m
        dem = dem + 1
    kq.append(s[vt:])
    return kq


def join(sep, ds):
    """Nối các chuỗi trong ds bằng sep."""
    kq = ""
    i = 0
    for v in ds:
        if i > 0:
            kq = kq + sep
        kq = kq + v
        i = i + 1
    return kq


def get(d, khoa, mac_dinh=None):
    """Thay cho d.get(khoa, mac_dinh)."""
    for k in d:
        if k == khoa:
            return d[k]
    return mac_dinh


def items(d):
    """Thay cho d.items(): trả list các cặp (khóa, giá trị)."""
    kq = []
    for k in d:
        kq.append((k, d[k]))
    return kq


def copy_list(ds):
    """Thay cho list(x): sao chép thành list mới."""
    kq = []
    for v in ds:
        kq.append(v)
    return kq


def copy_dict(d):
    """Thay cho dict(x): sao chép thành dict mới."""
    kq = {}
    for k in d:
        kq[k] = d[k]
    return kq

def in_list(x, ds):
    """Thay cho 'x in ds' với list/tuple/set."""
    for v in ds:
        if v == x:
            return True
    return False