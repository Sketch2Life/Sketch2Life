"""The three drawing topics and twenty-one subjects the Parent app offers (FEAT-113).

Every subject here has a drawing recipe and a guide pack (resources/guide_packs), so each
drawing step can teach. Topic ids keep their old spelling ("transport") so earlier history,
pictures and drafts still resolve. The older catalog (v2) stays in the repository for reading
old records; nothing offers it any more.
"""

from __future__ import annotations

CATALOG_REVISION = "parent-topic-catalog-vi-2026-12-v3"

# (subject_id, card title, guide subject, relation to the topic, aliases)
TOPICS = (
    {
        "topic_id": "animals",
        "title_vi": "Động vật",
        "description_vi": "Những con vật bé thường gặp",
        "aliases": ("động vật", "con vật", "thú vật", "animals"),
        "subjects": (
            ("cat", "Con mèo", "con mèo", "Bạn mèo nằm cuộn tròn hoặc rình cuộn len.", ("mèo", "cat")),
            ("dog", "Chú chó", "con chó", "Chú chó đón người thân ở cửa nhà.", ("chó", "dog")),
            ("chicken", "Con gà", "con gà", "Gà mẹ dẫn đàn con đi tìm hạt trong sân.", ("gà", "chicken")),
            ("fish", "Cá nhỏ", "con cá", "Cá bơi quanh rong dưới nước.", ("cá", "fish")),
            ("elephant", "Voi con", "con voi", "Voi dùng vòi lấy nước uống.", ("voi", "elephant")),
            ("rabbit", "Thỏ trắng", "con thỏ", "Thỏ nhảy qua bãi cỏ tìm cà rốt.", ("thỏ", "con thỏ", "rabbit")),
            ("duck", "Vịt con", "con vịt", "Vịt bơi trên ao cùng đàn con.", ("vịt", "con vịt", "duck")),
        ),
    },
    {
        "topic_id": "transport",
        "title_vi": "Phương tiện",
        "description_vi": "Những chuyến đi mỗi ngày",
        "aliases": ("phương tiện", "giao thông", "xe cộ", "transport"),
        "subjects": (
            ("car", "Ô tô", "chiếc ô tô", "Ô tô chở cả nhà đi dã ngoại.", ("ô tô", "xe hơi", "car")),
            ("bicycle", "Xe đạp", "chiếc xe đạp", "Bé đạp xe trong sân cùng người lớn.", ("xe đạp", "bicycle")),
            ("boat", "Thuyền buồm", "chiếc thuyền", "Thuyền buồm đi nhờ gió trên dòng sông êm.", ("thuyền", "thuyền buồm", "boat")),
            ("train", "Tàu hỏa", "đoàn tàu", "Đoàn tàu nối các toa qua đồng quê.", ("tàu hỏa", "đoàn tàu", "train")),
            ("airplane", "Máy bay", "chiếc máy bay", "Máy bay bay qua những đám mây.", ("máy bay", "airplane")),
            ("bus", "Xe buýt", "xe buýt", "Xe buýt đón các bạn nhỏ ở trạm dừng.", ("xe buýt", "xe bus", "bus")),
            ("truck", "Xe tải", "xe tải", "Xe tải chở rau ra chợ.", ("xe tải", "xe chở hàng", "truck")),
        ),
    },
    {
        "topic_id": "professions",
        "title_vi": "Nghề nghiệp",
        "description_vi": "Những người giúp ích cho mọi người",
        "aliases": ("nghề nghiệp", "nghề", "công việc", "professions"),
        "subjects": (
            ("doctor", "Bác sĩ", "bác sĩ", "Bác sĩ nghe tim và hỏi thăm bạn nhỏ.", ("bác sĩ", "bác sỹ", "doctor")),
            ("teacher", "Giáo viên", "giáo viên", "Cô giáo kể chuyện cho cả lớp nghe.", ("giáo viên", "cô giáo", "thầy giáo", "teacher")),
            ("chef", "Đầu bếp", "đầu bếp", "Đầu bếp nấu bữa trưa cho mọi người.", ("đầu bếp", "chef")),
            ("firefighter", "Lính cứu hỏa", "lính cứu hỏa", "Lính cứu hỏa dập lửa và cứu người.", ("lính cứu hỏa", "cứu hỏa", "firefighter")),
            ("police", "Chú công an", "chú công an", "Chú công an giúp bạn nhỏ qua đường.", ("công an", "chú công an", "cảnh sát", "police")),
            ("astronaut", "Phi hành gia", "phi hành gia", "Phi hành gia bay lên ngắm Trái Đất.", ("phi hành gia", "nhà du hành", "astronaut")),
            ("farmer", "Bác nông dân", "bác nông dân", "Bác nông dân ra đồng cuốc đất, gặt lúa.", ("nông dân", "bác nông dân", "farmer")),
        ),
    },
)
