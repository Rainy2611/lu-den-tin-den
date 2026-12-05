"""Tạo bộ 100 tin mẫu GIẢ LẬP có nhãn chuẩn: data/test_messages.csv

28 tin viết tay (nhiều tình huống khó) + 72 tin sinh từ mẫu câu (có sai chính tả, viết tắt, không dấu,
thiếu địa chỉ, tin trùng). Tên địa danh dùng để minh họa, nội dung hoàn toàn hư cấu, KHÔNG có dữ liệu thật.

Chạy:  python make_dataset.py
Bạn nên tự viết thêm/sửa tin cho đa dạng hơn, rồi tự rà lại cột nhãn (gold_*) trước khi đo.
"""
import csv
import random
import unicodedata

NEEDS_SEP = "|"

# (text, gold_location, gold_people, gold_priority, gold_needs, gold_dup_group, note)
HAND = [
    ("Cứu với!! nhà tui ở thôn 2 xã Phước Hòa, nước dâng tới mái rồi, có 5 người trong đó có 1 bé 2 tuổi, cần xuồng gấp", "Phước Hòa", 5, "P1", "di dời/cứu hộ", "H1", ""),
    ("bà ngoại 82 tuổi bị liệt nằm 1 mình tầng trệt, nước vào nhà đến ngực, khu phố 4 An Xuân", "An Xuân", 1, "P1", "di dời/cứu hộ", "H2", ""),
    ("nha minh o To 5 Cam Chau Hoi An, nuoc ngap 1m2, 4 nguoi, het mi goi voi nuoc uong", "Cẩm Châu", 4, "P2", "thực phẩm|nước uống", "", "không dấu"),
    ("Ngập nhẹ ngang sân thôi, nhà 3 người ổn, chỉ hỏi chỗ nào phát mì gói", "", 3, "P3", "thực phẩm|thông tin", "", "thiếu địa chỉ"),
    ("Có người bị cuốn trôi ở cầu tràn Điện Dương, 2 người đang bám cột điện", "Điện Dương", 2, "P1", "di dời/cứu hộ", "H3", ""),
    ("Chị ơi giúp nhà em với, ba em bị tiểu đường hết insulin 2 ngày rồi, nhà em ở Hòa Hương, nước chưa vào nhà", "Hòa Hương", None, "P2", "thuốc men", "", "người bệnh nhưng chưa nguy hiểm tức thời"),
    ("đường vào xóm Gò đang ngập sâu, khoảng 20 hộ bị cô lập, chưa có ai bị thương, cần lương thực", "xóm Gò", None, "P2", "thực phẩm", "", "20 hộ -> số người để trống"),
    ("Phụ nữ mang thai 8 tháng chuyển dạ, nhà ở khu phố 2 Minh An, nước ngập đường xe không vào được", "Minh An", 1, "P1", "y tế khẩn cấp|di dời/cứu hộ", "", ""),
    ("Nước đang rút dần rồi nhưng nhà còn bùn, cần người dọn", "", None, "P3", "dọn dẹp", "", "thiếu địa chỉ"),
    ("xin hỏi điểm trú an toàn gần Trường Xuân ở đâu ạ", "Trường Xuân", None, "P3", "thông tin", "", ""),
    ("ông Bảy 75t ở thôn 1 Điện Nam ho sặc sụa, khó thở, nước ngập đùi", "Điện Nam", 1, "P1", "y tế khẩn cấp", "", "viết tắt tuổi"),
    ("Nhà em 6 người nước lên 80cm, mẹ em bị cao huyết áp hết thuốc, đã lên gác lửng, xin thuốc và thức ăn. Địa chỉ: tổ 3 phường Phước Hòa", "Phước Hòa", 6, "P2", "thuốc men|thực phẩm", "", "đã ở chỗ cao"),
    ("NƯỚC LÊN NHANH QUÁ!!! thôn 4 xã Quế Phú, ko biết chạy đâu, có 2 cháu nhỏ", "Quế Phú", 2, "P1", "di dời/cứu hộ", "", ""),
    ("báo cáo: đoạn QL1A gần cầu Câu Lâu ngập 40cm xe máy khó đi", "Câu Lâu", None, "P3", "thông tin", "", "tin về đường, không phải cầu cứu"),
    ("Trời ơi cứu em, nước vô nhà rồi, em đang ở một mình", "", 1, "P1", "di dời/cứu hộ", "", "thiếu địa chỉ; nguyên tắc thận trọng: giữ P1 và gắn cờ"),
    ("Gia đình em 4 người ở thôn 5 Thăng Phước, nước ngập 1.5m, đã lên nóc nhà, trời tối rồi", "Thăng Phước", 4, "P1", "di dời/cứu hộ", "", ""),
    ("Cần 30 thùng mì và 20 can nước cho điểm sơ tán trường tiểu học Tam Phú", "Tam Phú", None, "P2", "thực phẩm|nước uống", "", ""),
    ("hộ ông Nguyễn Văn Ba thôn 3 Phước Hòa hết gạo 2 ngày, 3 nhân khẩu, nước ngập 50cm", "Phước Hòa", 3, "P2", "thực phẩm", "", ""),
    ("alo nhà e cách chợ Hội An 200m ngập tới thắt lưng, có ông nội 90 tuổi, e đã lên lầu, chưa nguy hiểm", "Hội An", None, "P2", "di dời/cứu hộ", "", "đã lên chỗ cao"),
    ("Sạt lở đất vùi nhà ông Hai ở thôn 6 Phước Công, chưa biết có mấy người bên trong", "Phước Công", None, "P1", "di dời/cứu hộ", "", ""),
    ("Mọi người cẩn thận tin giả nhé, có ai bảo xả lũ lúc 2h sáng là sai, chưa có thông báo chính thức", "", None, "P3", "thông tin", "", "không phải cầu cứu"),
    ("Cháu bé 3 tuổi sốt cao co giật, nhà ở khu 7 Điện Ngọc, đường ngập xe cấp cứu không vào được", "Điện Ngọc", 1, "P1", "y tế khẩn cấp|di dời/cứu hộ", "", ""),
    ("nhà em ngập 30cm, 2 người lớn, tự lo được ạ, chỉ báo để mọi người biết", "", 2, "P3", "", "", "thiếu địa chỉ"),
    ("Điểm sơ tán nhà văn hóa thôn 3 Tiên Phước sắp hết chỗ, đang có 120 người, thiếu chăn mền", "Tiên Phước", 120, "P2", "chăn màn/vật dụng", "", ""),
    ("Nhà ở thôn 2 Phước Hòa mình đã báo hồi sáng rồi nha, vẫn chưa ai tới, nước lên thêm 20cm nữa rồi", "Phước Hòa", None, "P1", "di dời/cứu hộ", "H1", "cập nhật cho ca cũ"),
    ("Điện Dương cầu tràn có 2 người bị nước cuốn, cứu hộ chưa đến", "Điện Dương", 2, "P1", "di dời/cứu hộ", "H3", "báo trùng"),
    ("bà Tư 82t liệt ở An Xuân khu phố 4 nước tới ngực, nhờ ai qua giúp", "An Xuân", 1, "P1", "di dời/cứu hộ", "H2", "báo trùng"),
    ("Nhà tôi ở thôn 2 Phước Hòa nhưng cuối xóm, 3 người, nước nửa mét, tạm ổn, cần nước uống", "Phước Hòa", 3, "P2", "nước uống", "", "KHÓ: cùng thôn với tin 1 nhưng là hộ khác (không được gộp)"),
]

COMMUNES = ["Tam Phú", "Tam Thăng", "Hòa Thuận", "Điện Phong", "Điện Hồng", "Cẩm Hà", "Cẩm Thanh", "Duy Hải",
            "Duy Phước", "Đại Hòa", "Đại Cường", "Phước Lộc", "Phước Sơn", "Quế Xuân", "Quế Hiệp", "Bình Trị",
            "Bình Lâm", "Tam Hiệp", "Tam Xuân", "Kỳ Phú", "Thăng Hưng", "Thăng Trường", "Phú Thịnh", "Núi Thành Nam"]
LOC_FORMS = ["thôn {t}, xã {c}", "khu phố {t} phường {c}", "tổ {t} {c}", "xóm {t} {c}", "thôn {t} xã {c}"]
VULS = ["bà cụ 80 tuổi", "em bé 1 tuổi", "người liệt giường", "phụ nữ mang thai", "cụ ông 78 tuổi", "bé 4 tuổi"]

# mẫu theo mức; (template, needs, dùng_n)
P1_T = [
    ("Cứu với! {loc}, nước lên nhanh quá, gần tới mái nhà, nhà có {n} người có {vul}, cần xuồng gấp", "di dời/cứu hộ", True),
    ("{loc} có {vul} bị mắc kẹt trong nhà, nước ngập tới ngực, {n} người, xin cứu hộ", "di dời/cứu hộ", True),
    ("Nước dâng nhanh, gia đình {n} người ở {loc} phải lên nóc nhà, có {vul}", "di dời/cứu hộ", True),
    ("Sạt lở sau nhà, {loc}, {n} người đang mắc kẹt, gọi giúp", "di dời/cứu hộ", True),
    ("{vul} bị ngất, {loc}, nước ngập đường xe không vào được, cần cấp cứu", "y tế khẩn cấp|di dời/cứu hộ", False),
]
P2_T = [
    ("{loc} nước ngập {d}cm, nhà {n} người hết gạo từ hôm qua, xin hỗ trợ", "thực phẩm", True),
    ("{loc} nước ngập {d}cm, nhà {n} người hết nước sạch để uống, xin giúp", "nước uống", True),
    ("Xin hỗ trợ thuốc huyết áp cho nhà {n} người ở {loc}, nước chưa rút", "thuốc men", True),
    ("{loc} nước còn lên, {n} người muốn di dời sớm sang nhà văn hóa", "di dời/cứu hộ", True),
    ("Nhà {n} người ở {loc} thiếu chăn mền áo ấm, nước ngập {d}cm", "chăn màn/vật dụng", True),
]
P3_T = [
    ("{loc} ngập nhẹ ngang sân, {n} người, cần ít mì gói", "thực phẩm", True),
    ("Xin hỏi điểm trú an toàn gần {loc} ạ", "thông tin", False),
    ("Nước đang rút, {loc} còn nhiều bùn, cần người dọn giúp", "dọn dẹp", False),
    ("{loc} ngập 20cm, nhà {n} người vẫn ổn, báo cho tổ trực biết", "", True),
]
PREFIX2 = ["Báo thêm: ", "Hàng xóm báo giúp: ", "Nhắc lại tin trước: ", "Em là người nhà, báo lần nữa: "]


def strip_accents(s):
    s = unicodedata.normalize("NFC", s)
    out = []
    for ch in s:
        if ch in "đĐ":
            out.append("d" if ch == "đ" else "D")
        else:
            out.append("".join(c for c in unicodedata.normalize("NFD", ch) if unicodedata.category(c) != "Mn"))
    return "".join(out)


def style(text, rng):
    if rng.random() < 0.28:
        text = strip_accents(text)
    if rng.random() < 0.28:
        for a, b in [(" không", " ko"), (" người", " ng"), (" nước", " nc"), (" rồi", " r"), (" xin ", " xin "), (" giúp", " giùm")]:
            text = text.replace(a, b)
    if rng.random() < 0.12:
        text = text.upper()
    if rng.random() < 0.12:
        text += "!!!"
    return text


def make_generated(rng):
    rows = []
    households = []
    pri = ["P1"] * 18 + ["P2"] * 24 + ["P3"] * 18
    rng.shuffle(pri)
    missing_idx = set(rng.sample(range(60), 8))
    for i, p in enumerate(pri):
        households.append({
            "p": p, "c": rng.choice(COMMUNES), "t": rng.randint(1, 9), "n": rng.randint(2, 7), "d": rng.choice([50, 60, 70, 80, 90]),
            "vul": rng.choice(VULS), "form": rng.choice(LOC_FORMS), "missing": i in missing_idx,
        })
    dup_idx = rng.sample([i for i, h in enumerate(households) if not h["missing"]], 12)

    def render(h, tpl_list, forbid=None):
        choices = [t for t in tpl_list if t != forbid]
        tpl = rng.choice(choices)
        loc = "nhà mình" if h["missing"] else h["form"].format(t=h["t"], c=h["c"])
        text = tpl[0].format(loc=loc, n=h["n"], d=h["d"], vul=h["vul"])
        text = text[0].upper() + text[1:]
        if h["missing"]:
            text = text.replace("Nhà mình", "Nhà mình")
        return text, tpl

    gcount = 0
    for i, h in enumerate(households):
        tpls = {"P1": P1_T, "P2": P2_T, "P3": P3_T}[h["p"]]
        text, tpl = render(h, tpls)
        uses_n = tpl[2]
        loc_gold = "" if h["missing"] else h["c"]
        grp = ""
        if i in dup_idx:
            gcount += 1
            grp = f"G{gcount}"
        rows.append((style(text, rng), loc_gold, h["n"] if uses_n else None, h["p"], tpl[1], grp, "sinh từ mẫu" + (", thiếu địa chỉ" if h["missing"] else "")))
        if i in dup_idx:
            text2, tpl2 = render(h, tpls, forbid=tpl)
            text2 = rng.choice(PREFIX2) + text2[0].lower() + text2[1:]
            rows.append((style(text2, rng), loc_gold, h["n"] if tpl2[2] else None, h["p"], tpl2[1], grp, "báo trùng, sinh từ mẫu"))
    return rows


def main():
    rng = random.Random(42)
    rows = HAND + make_generated(rng)
    assert len(rows) == 100, len(rows)
    rng.shuffle(rows)
    # Đánh lại nhóm trùng theo thứ tự xuất hiện để dễ đọc
    with open("data/test_messages.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "text", "gold_location", "gold_people", "gold_priority", "gold_needs", "gold_dup_group", "note"])
        for i, r in enumerate(rows, 1):
            w.writerow([i, r[0], r[1], "" if r[2] is None else r[2], r[3], r[4], r[5], r[6]])
    from collections import Counter
    print("Đã tạo data/test_messages.csv:", len(rows), "tin")
    print("Phân bố mức:", dict(Counter(r[3] for r in rows)))
    print("Số nhóm trùng:", len({r[5] for r in rows if r[5]}))
    print("Tin thiếu địa chỉ:", sum(1 for r in rows if not r[1]))


if __name__ == "__main__":
    main()
