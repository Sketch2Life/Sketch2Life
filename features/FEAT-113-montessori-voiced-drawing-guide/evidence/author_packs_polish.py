"""Amendment 8: the child-facing sentences of the 15 packs say more of what each thing DOES.

Animals: how it moves, eats and lives. Vehicles: what it is for and how it runs. Professions: what they do and how.
Only the steps below change; every other step, the kb, facts and sources stay as authored. The `voice` clauses are rebuilt from
the new sentences, so each changed step needs its clips re-rendered (the audio file name is a hash of the clauses).

    python author_packs_polish.py            # patch the JSON packs in place
"""

import json
import re
import sys
from pathlib import Path

PACKS = Path(__file__).resolve().parents[3] / "backend" / "src" / "sketch2life" / "resources" / "guide_packs"
MAX_CORE, MAX_MORE, MAX_CHALLENGE, MAX_CLAUSE = 120, 220, 160, 100

# subject -> part -> (core, more, challenge or None to keep, lead sentence or None for "Đây là <term>.")
EDITS = {
    "car": {
        "thân xe": ("Thân xe là vỏ cứng che mưa nắng cho người ngồi trong. Ô tô chở người và đồ đi xa.",
                    "Trong xe có ghế và dây an toàn. Xe nhà chở gia đình, xe buýt chở nhiều người, xe tải chở hàng, xe cứu thương chở người bệnh.", None, None),
        "bánh xe": ("Ô tô có bốn bánh tròn. Bánh quay thì xe lăn đi trên đường.",
                    "Vỏ bánh bằng cao su có rãnh để bám đường, đỡ trơn khi mưa. Bánh tròn lăn êm, còn bánh vuông thì xe giật nảy.", None, None),
        "trục": ("Bánh xe gắn vào trục. Trục quay thì bánh xe quay theo.",
                 "Động cơ làm trục quay. Người lái đạp chân ga cho xe đi nhanh hơn, đạp phanh cho xe chậm lại và dừng.",
                 "Muốn xe đi nhanh hơn, người lái đạp bàn đạp nào: chân ga hay phanh?", None),
        "cửa sổ": ("Cửa sổ xe bằng kính trong suốt để người ngồi nhìn ra ngoài và người lái nhìn đường.",
                   "Kính chắn gió và bụi. Khi mưa, cần gạt nước lau kính cho người lái nhìn rõ. Không thò đầu hay tay ra ngoài khi xe chạy.", None, None),
        "đèn": ("Đèn trước chiếu sáng đường buổi tối. Đèn còn giúp người khác nhìn thấy xe.",
                "Đèn phanh màu đỏ sáng khi xe chậm lại. Đèn báo rẽ nháy cho biết xe sắp rẽ. Đèn là lời nhắn không cần nói của người lái.", None, None),
    },
    "bicycle": {
        "bánh sau": ("Đạp bàn đạp, sợi xích kéo bánh sau quay và đẩy xe đi tới.",
                     "Xe đạp không cần xăng, chạy bằng sức chân của người. Bánh sau có răng nhỏ, xích móc vào răng nên bánh quay theo.", None, None),
        "khung": ("Khung xe nối các bộ phận lại với nhau và đỡ người ngồi.",
                  "Khung làm bằng kim loại vừa nhẹ vừa chắc. Hình tam giác rất vững nên xe chở được cả người lớn.", None, None),
        "càng": ("Ghi đông là tay lái. Xoay ghi đông thì xe rẽ trái hoặc rẽ phải.",
                 "Càng xe nối ghi đông với bánh trước nên bánh trước xoay theo tay lái. Phanh nằm ngay ở tay lái: bóp phanh thì xe chậm lại rồi dừng.", None, None),
        "bánh trước": ("Bánh trước dẫn đường và giúp xe đổi hướng.",
                       "Xe đạp đang chạy ít bị đổ vì người đi giữ thăng bằng. Muốn dừng thì bóp phanh rồi chống chân xuống đất.", None, None),
        "yên": ("Yên là chỗ ngồi của người đi xe. Có thể nâng lên hạ xuống cho vừa chân.",
                "Ngồi vừa yên thì đạp nhẹ nhàng, đỡ mỏi chân. Khi đi xe đạp, con luôn đội mũ bảo hiểm.",
                "Vì sao khi đi xe đạp con cần đội mũ bảo hiểm?", None),
        "bàn đạp": ("Đặt chân lên bàn đạp rồi đạp, xe sẽ chạy.",
                    "Hai chân đạp lần lượt, bánh quay đều. Đạp nhanh xe đi nhanh, đạp chậm xe đi chậm. Đi xe đạp rất sạch, không có khói.", None, None),
    },
    "boat": {
        "thân thuyền": ("Thân thuyền rỗng bên trong nên thuyền nổi trên mặt nước.",
                        "Thuyền đẩy nước ra hai bên và nước nâng thuyền lên. Thuyền chở người, chở hàng và chở cá đi trên sông biển.", None, None),
        "cột buồm": ("Cột buồm là cây cột cao đứng thẳng để giữ cánh buồm.",
                     "Cột phải thật vững để buồm hứng gió mà thuyền không bị đổ. Ngày xưa người ta đi xa trên biển nhờ thuyền buồm.", None, None),
        "buồm nhỏ": ("Buồm nhỏ ở phía trước đón thêm gió và giúp thuyền rẽ dễ hơn.",
                     "Có hai buồm thì thuyền đón được nhiều gió hơn. Thuyền có động cơ thì chạy được cả khi không có gió.", None, None),
        "sóng": ("Sóng là mặt nước nhấp nhô. Thuyền nổi và bập bềnh trên sóng.",
                 "Gió to thì sóng lớn, thuyền không ra khơi. Đi thuyền, ai cũng phải mặc áo phao để an toàn.",
                 "Vì sao đi thuyền phải mặc áo phao?", None),
    },
    "train": {
        "đầu tàu": ("Đầu tàu kéo các toa phía sau. Người lái tàu ngồi trong buồng lái.",
                    "Đoàn tàu có đầu tàu và nhiều toa nối nhau: toa chở người, toa chở hàng. Tàu chạy theo đường ray từ ga này đến ga khác.",
                    "Tàu dừng ở ga để làm gì? Con đoán thử nhé.", None),
        "cửa sổ": ("Qua cửa sổ, người lái tàu nhìn đường ray và đèn tín hiệu phía trước.",
                   "Đèn xanh thì tàu đi tiếp, đèn đỏ thì tàu phải dừng. Người lái luôn chú ý để tàu chạy an toàn và dừng đúng ga.", None, None),
    },
    "airplane": {
        "thân": ("Thân máy bay dài như chiếc ống. Bên trong có ghế cho hành khách ngồi.",
                 "Máy bay chở người và hàng đi rất xa, nhanh hơn xe và tàu. Thân thon dài giúp máy bay lướt qua không khí.", None, None),
    },
    "doctor": {
        "áo choàng": ("Bác sĩ khám bệnh và giúp người ốm mau khỏe. Áo choàng trắng giữ cho sạch.",
                      "Trước khi khám, bác sĩ rửa tay thật sạch. Bác sĩ làm ở bệnh viện, phòng khám và cả trạm y tế gần nhà.", None, None),
        "đầu": ("Bác sĩ hỏi con đau ở đâu, rồi nghe con kể và nhìn thật kỹ.",
                "Sau đó bác sĩ khám: sờ trán xem có sốt không, nhìn họng, nghe tim và phổi. Con kể càng rõ thì bác sĩ chữa càng đúng.", None, None),
        "tóc": ("Ai cũng có thể làm bác sĩ, dù tóc ngắn hay tóc dài, là nam hay nữ.",
                "Bác sĩ học rất nhiều năm, làm việc cẩn thận và biết thương người bệnh. Khi khám, bác sĩ buộc gọn tóc cho sạch.", None, None),
        "mắt": ("Bác sĩ nhìn kỹ vào mắt, họng và tai để tìm chỗ đau.",
                "Bác sĩ dùng đèn nhỏ soi vào họng và tai. Bác sĩ mỉm cười và nói trước việc mình sắp làm để con bớt sợ.", None, None),
        "ống nghe": ("Ống nghe giúp bác sĩ nghe tim đập và hơi thở trong phổi.",
                     "Bác sĩ đặt đầu tròn của ống nghe lên ngực con. Tim khỏe đập đều như tiếng trống nhỏ: lub-dub. Nghe xong, bác sĩ biết tim phổi có khỏe không.", None, None),
        "túi áo": ("Túi áo đựng bút và dụng cụ nhỏ để bác sĩ lấy ra nhanh khi cần.",
                   "Bác sĩ ghi lại bệnh để lần sau chữa đúng, rồi dặn con uống thuốc và nghỉ ngơi. Khi cần cấp cứu, người lớn gọi 115.", None, None),
    },
    "teacher": {
        "áo": ("Giáo viên dạy các bạn chữ, số và nhiều điều hay ở trường.",
               "Trước giờ học, giáo viên chuẩn bị bài, tranh và đồ dùng. Giờ học có hát, kể chuyện, vẽ và chơi để các bạn thích học.", None, None),
        "đầu": ("Giáo viên nhìn và lắng nghe xem bạn nào cần được giúp.",
                "Bạn nào chưa hiểu, giáo viên giảng lại thật chậm và làm mẫu cho bạn xem. Muốn hỏi thì con giơ tay nhé.",
                "Khi chưa hiểu bài, con giơ tay hỏi giáo viên. Con thử giơ tay nào!", None),
        "sách": ("Giáo viên mở sách ra đọc và kể chuyện cho cả lớp nghe.",
                 "Giáo viên vừa đọc vừa chỉ vào tranh và hỏi: con thấy gì? Nhờ vậy các bạn biết thêm nhiều từ mới và yêu sách hơn.", None, None),
    },
    "chef": {
        "áo": ("Đầu bếp nấu các món ăn ngon trong bếp. Áo trắng giữ cho sạch.",
               "Đầu bếp rửa tay rồi mới nấu. Họ chọn rau, thịt, cá tươi, rửa sạch, cắt nhỏ rồi nấu chín.", None, None),
        "đầu": ("Đầu bếp dùng mắt, mũi và lưỡi để biết món ăn đã ngon chưa.",
                "Mắt nhìn màu, mũi ngửi mùi, lưỡi nếm vị. Nếm xong, đầu bếp thêm chút gia vị cho vừa miệng.", None, None),
        "muôi": ("Muôi dùng để khuấy nồi và múc canh, múc súp.",
                 "Cán muôi dài để tay tránh xa hơi nóng. Nấu xong, đầu bếp bày món ra đĩa thật đẹp để mọi người cùng thưởng thức.", None, None),
    },
    "police": {
        "mắt": ("Công an quan sát xe cộ và người đi đường để giữ an toàn giao thông.",
                "Công an giơ tay ra hiệu cho xe dừng hay đi và giúp người đi bộ qua đường. Đèn đỏ thì dừng, đèn xanh thì đi.", None, None),
    },
    "firefighter": {
        "vòi nước": ("Vòi nước dẫn nước từ xe cứu hỏa tới đám cháy.",
                     "Xe chở bồn nước, vòi và thang. Máy bơm đẩy nước chạy mạnh qua vòi tới nơi có lửa.", None, None),
        "tia nước": ("Tia nước phun mạnh vào gốc lửa để dập tắt ngọn lửa.",
                     "Nước làm lửa nguội đi rồi tắt. Lính cứu hỏa làm việc theo nhóm: người cầm vòi, người cứu người. Khi có cháy, người lớn gọi 114.", None, None),
    },
    "cat": {
        "thân": ("Thân mèo mềm và dẻo nên mèo cuộn tròn được và chui qua chỗ hẹp.",
                 "Cột sống mèo rất dẻo nên mèo vươn người, xoay mình và thường tiếp đất bằng bốn chân. Mèo rình khẽ rồi vồ rất nhanh.", None, "Đây là thân mèo."),
        "chân": ("Chân mèo có đệm thịt mềm nên mèo bước đi rất khẽ.",
                 "Móng mèo thu vào được. Cần leo trèo hay bắt mồi, mèo mới thò móng ra. Mèo nhảy cao gấp mấy lần thân mình.", None, "Đây là chân mèo."),
    },
    "dog": {
        "thân": ("Thân chó khỏe và nhanh nhẹn nên chó chạy, nhảy và chơi được lâu.",
                 "Chó chạy, nhảy, đào đất và bơi được. Mỗi ngày chó cần đi dạo để cơ thể khỏe và tâm trạng vui vẻ.", None, "Đây là thân chó."),
        "đầu": ("Đầu chó có mõm dài, giúp chó ngửi, cắn và ăn.",
                "Mũi ở đầu mõm rất nhạy nên chó biết nhiều điều xung quanh nhờ ngửi. Trời nóng, chó thè lưỡi ra để làm mát người.", None, "Đây là đầu chó."),
    },
    "chicken": {
        "mào": ("Mào là chiếc mũ thịt màu đỏ trên đầu gà. Mỏ nhọn và cứng giúp gà mổ hạt.",
                "Gà không có răng. Gà nuốt hạt, rồi dạ dày có sạn nghiền nhỏ thức ăn. Gà trống thường có mào to hơn gà mái.", None, "Đây là mào gà."),
        "cánh": ("Gà có cánh nhưng chỉ bay được một đoạn ngắn, như lên cành hay qua hàng rào.",
                 "Gà mẹ xòe cánh che chở đàn gà con. Gà mái ấp trứng khoảng hai mốt ngày thì gà con nở.", None, "Đây là cánh gà."),
    },
    "elephant": {
        "thân": ("Voi là con vật to nhất sống trên cạn. Thân voi to và rất nặng.",
                 "Voi ăn cỏ, lá, cành cây và uống nhiều nước mỗi ngày. Cả ngày voi đi tìm và ăn thức ăn để có sức.", None, "Đây là thân voi."),
    },
}


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p for p in parts if p]


def main() -> int:
    problems: list[str] = []
    changed = 0
    for subject, edits in EDITS.items():
        path = PACKS / f"vi.{subject}.pack.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        by_part = {step["part"]: step for step in raw["steps"]}
        for part, (core, more, challenge, lead) in edits.items():
            step = by_part.get(part)
            if step is None:
                problems.append(f"{subject}: no step {part}")
                continue
            if len(core) > MAX_CORE or len(more) > MAX_MORE or (challenge and len(challenge) > MAX_CHALLENGE):
                problems.append(f"{subject}/{part}: too long core={len(core)} more={len(more)}")
            core_clauses = [lead or f"Đây là {step['term_vi']}."] + sentences(core)
            more_clauses = sentences(more)
            if len(core_clauses) > 3 or len(more_clauses) > 3 or any(len(c) > MAX_CLAUSE for c in core_clauses + more_clauses):
                problems.append(f"{subject}/{part}: clauses {len(core_clauses)}/{len(more_clauses)} "
                                f"{[len(c) for c in core_clauses + more_clauses]}")
            step["knowledge"]["core_vi"] = core
            step["knowledge"]["more_vi"] = more
            if challenge:
                step["knowledge"]["challenge_vi"] = challenge
            step["voice"] = {"core": core_clauses, "more": more_clauses}
            changed += 1
        if not problems:
            path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{changed} steps patched" if not problems else "NOT WRITTEN:\n" + "\n".join(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
