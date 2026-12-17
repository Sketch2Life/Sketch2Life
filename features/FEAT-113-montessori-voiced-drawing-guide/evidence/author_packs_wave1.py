"""Wave 1 authoring pass (2026-12-16): rewrites the steps that changed with the crayon pictures and the five professions,
replaces the unverified-draft source marker by the web sources read on 2026-12-16, and rebuilds the knowledge-base part list.

Run from the repository root:  python features/FEAT-113-montessori-voiced-drawing-guide/evidence/author_packs_wave1.py
Texts stay DRAFT: no reviewer has signed them, so no pack is marked APPROVED here.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
PACKS = Path("backend/src/sketch2life/resources/guide_packs")
CHECKED = "2026-12-16"

SRC = {
    "aaha-cats": ("AAHA: interesting facts about cats", "https://www.aaha.org/resources/lets-get-purr-sonal-interesting-facts-about-cats/"),
    "catster-kids": ("Catster: cat facts for kids", "https://www.catster.com/lifestyle/cat-facts-for-kids/"),
    "pbs-dog-nose": ("PBS NOVA: dogs' sense of smell", "https://www.pbs.org/wgbh/nova/article/dogs-sense-of-smell"),
    "petmd-dog-nose": ("PetMD: dog nose facts", "https://www.petmd.com/blogs/thedailyvet/dr-coates/2015/february/your-dogs-nose-even-more-powerful-you-think-32503"),
    "nzp-chicken": ("Smithsonian National Zoo: domestic chicken", "https://nationalzoo.si.edu/animals/domestic-chicken"),
    "ext-chicken": ("eXtension: external anatomy of chickens", "https://poultry.extension.org/articles/poultry-anatomy/external-anatomy-of-chickens/"),
    "tpwd-fish": ("Texas Parks and Wildlife: how do fish breathe", "https://tpwd.texas.gov/education/kids-old/wild-things/fish/how-do-fish...breathe"),
    "nps-fish": ("US National Park Service: breathing underwater", "https://www.nps.gov/articles/blue-in-the-face-breathing-underwater.htm"),
    "dw-gills": ("Discover Wildlife: how do fish breathe", "https://www.discoverwildlife.com/animal-facts/fish-gills"),
    "lsci-ears": ("Live Science: why do elephants have big ears", "https://www.livescience.com/animals/elephants/why-do-elephants-have-big-ears"),
    "nd-elephant": ("University of Notre Dame: how the largest land animal stays cool", "https://sites.nd.edu/biomechanics-in-the-wild/2021/04/06/how-the-largest-land-animal-stays-cool-and-what-we-can-learn-from-it/"),
    "nhtsa-seat": ("NHTSA: car seats and booster seats", "https://www.nhtsa.gov/vehicle-safety/car-seats-and-booster-seats"),
    "markham-bike": ("Markham Public Library: bicycle basics and helmet safety", "https://www.markham.library.on.ca/neighbourhood-services/walking-and-cycling/cycling/bicycle-basics-helmet-safety"),
    "bccc-bike": ("BC Cycling Coalition: bicycles and how they work", "https://www.bccc.bc.ca/bikesense-index/bicycles-and-how-they-work"),
    "kiddle-sail": ("Kiddle: sailing facts for kids", "https://kids.kiddle.co/Sailing"),
    "boated-sail": ("Boat-Ed: parts of a sailboat", "https://www.boat-ed.com/kansas/studyGuide/Parts-of-a-Sailboat/10101701_138956/"),
    "hsw-train": ("HowStuffWorks: how trains work", "https://science.howstuffworks.com/transport/engines-equipment/train.htm"),
    "kiddle-train": ("Kiddle: train facts for kids", "https://kids.kiddle.co/Train"),
    "nasa-lift": ("NASA Glenn: how wings make lift", "https://www.grc.nasa.gov/WWW/k-12/airplane/right2.html"),
    "nasa-aero": ("NASA: what is aerodynamics (kids)", "https://www.nasa.gov/learning-resources/for-kids-and-students/what-is-aerodynamics/"),
    "cc-steth": ("Cleveland Clinic: stethoscope", "https://my.clevelandclinic.org/health/articles/stethoscope"),
    "stanford-steth": ("Stanford Medicine: listen up", "https://stanmed.stanford.edu/listen-up/"),
    "rr-readaloud": ("Reading Rockets: repeated interactive read-alouds", "https://www.readingrockets.org/topics/comprehension/articles/repeated-interactive-read-alouds-preschool-and-kindergarten"),
    "psu-readtalk": ("Penn State Extension: read and talk with preschoolers", "https://extension.psu.edu/programs/betterkidcare/news/read-and-talk-support-interactive-book-reading-with-preschoolers"),
    "cia-chef": ("Culinary Institute of America: history of the chef's uniform", "https://www.ciachef.edu/blog/the-fascinating-history-of-the-chefs-uniform/"),
    "ehl-chef": ("EHL: why do chefs wear white", "https://insights.ehl.edu/why-do-chefs-wear-white"),
    "mcmd-fire": ("Montgomery County Fire and Rescue: firefighter gear", "https://www2.montgomerycountymd.gov/content/frs-safe/kids/firefighter_gear/firefighter_gear.pdf"),
    "fdny-gear": ("FDNY Smart: protective gear", "https://www.fdnysmart.org/protective-gear/"),
    "gov-vn": ("UK government: Vietnam, getting help", "https://gov.uk/foreign-travel-advice/vietnam/getting-help"),
    "mfat-vn": ("New Zealand MFAT: essential numbers in Viet Nam", "https://mfat.govt.nz/en/countries-and-regions/asia/viet-nam/new-zealand-embassy/essential-numbers"),
    "pbs-police": ("PBS Meet the Helpers: police officer", "https://www.pbs.org/video/meet-the-helpers-police-officer-in-depth-pxd7ms"),
    "bens-police": ("Ben's Guide (archive): police officer", "https://webarchive.library.unt.edu/eot2008/20081105041933/http:/bensguide.gpo.gov/k-2/neighborhood/policeofficer.html"),
}

# facts: id -> (text, [source ids]); every fact has two web sources
FACTS = {
    "cat": [
        ("cat-whiskers", "Râu mèo là bộ phận cảm nhận rất nhạy, giúp mèo nhận biết vật xung quanh.", ["aaha-cats", "catster-kids"]),
        ("cat-ears", "Tai mèo xoay được để xác định tiếng động đến từ đâu.", ["catster-kids", "aaha-cats"]),
        ("cat-claws", "Móng mèo thu vào được và thò ra khi cần leo trèo hoặc bắt mồi.", ["catster-kids", "aaha-cats"]),
        ("cat-tail", "Đuôi giúp mèo giữ thăng bằng khi nhảy và đi trên chỗ hẹp.", ["catster-kids", "aaha-cats"]),
    ],
    "dog": [
        ("dog-nose", "Khứu giác là giác quan mạnh nhất của chó, nhạy hơn người rất nhiều lần.", ["pbs-dog-nose", "petmd-dog-nose"]),
        ("dog-wet-nose", "Lớp chất nhầy trên mũi ướt giúp chó bắt các hạt mùi.", ["pbs-dog-nose", "petmd-dog-nose"]),
    ],
    "chicken": [
        ("chicken-comb", "Mào giúp gà tỏa bớt nhiệt và cho biết gà khỏe hay không.", ["ext-chicken", "nzp-chicken"]),
        ("chicken-beak", "Mỏ gà cứng, dùng để mổ thức ăn và chải lông.", ["ext-chicken", "nzp-chicken"]),
        ("chicken-wing", "Gà có cánh nhưng chỉ bay được quãng ngắn.", ["ext-chicken", "nzp-chicken"]),
    ],
    "fish": [
        ("fish-gills", "Phần lớn loài cá lấy khí ô-xi trong nước bằng mang.", ["tpwd-fish", "nps-fish", "dw-gills"]),
        ("fish-tail", "Cá quẫy đuôi và uốn mình để bơi tới trước; các vây giúp lái và giữ thăng bằng.", ["tpwd-fish", "dw-gills"]),
    ],
    "elephant": [
        ("elephant-ears", "Tai voi có nhiều mạch máu; máu tỏa nhiệt ra không khí, giúp voi mát hơn.", ["lsci-ears", "nd-elephant"]),
        ("elephant-trunk", "Voi dùng vòi hút nước rồi phun vào miệng hoặc lên lưng, và hất bụi lên người.", ["lsci-ears", "nd-elephant"]),
    ],
    "car": [
        ("car-belt", "Dây an toàn phải đeo thấp qua đùi và qua vai, ngực; trẻ nhỏ ngồi ghế sau.", ["nhtsa-seat", "nhtsa-seat"]),
    ],
    "bicycle": [
        ("bike-helmet", "Đội mũ bảo hiểm vừa vặn, đúng tiêu chuẩn khi đi xe đạp.", ["markham-bike", "bccc-bike"]),
        ("bike-chain", "Xích truyền lực từ đĩa bàn đạp tới bánh sau.", ["markham-bike", "bccc-bike"]),
    ],
    "boat": [
        ("boat-parts", "Thuyền buồm gồm thân thuyền, cột buồm và cánh buồm; buồm gắn vào cột buồm.", ["kiddle-sail", "boated-sail"]),
        ("boat-wind", "Gió căng buồm đẩy thuyền đi; thuyền không đi thẳng ngược gió được mà đi chéo.", ["kiddle-sail", "boated-sail"]),
    ],
    "train": [
        ("train-wheels", "Bánh sắt thép lăn trên hai thanh ray thép, đường ray dẫn hướng cho tàu.", ["hsw-train", "kiddle-train"]),
        ("train-engine", "Đầu tàu tạo lực kéo các toa phía sau; tàu hơi nước đốt nhiên liệu tạo hơi nước.", ["hsw-train", "kiddle-train"]),
    ],
    "airplane": [
        ("plane-lift", "Cánh có hình dạng riêng nên không khí chảy qua tạo lực nâng giữ máy bay trên cao.", ["nasa-lift", "nasa-aero"]),
        ("plane-thrust", "Cánh không đẩy máy bay tới trước; động cơ làm việc đó.", ["nasa-lift", "nasa-aero"]),
    ],
    "doctor": [
        ("doc-steth", "Bác sĩ dùng ống nghe để nghe tiếng tim, phổi và ruột.", ["cc-steth", "stanford-steth"]),
        ("doc-heart", "Tim khỏe đập đều, nghe như tiếng lub-dub.", ["cc-steth", "stanford-steth"]),
        ("doc-emergency", "Số cấp cứu y tế ở Việt Nam là 115.", ["gov-vn", "mfat-vn"]),
    ],
    "teacher": [
        ("teacher-read", "Trẻ học từ mới tốt hơn khi người lớn đọc sách cùng trẻ và đặt câu hỏi, chứ không chỉ đọc to.", ["rr-readaloud", "psu-readtalk"]),
        ("teacher-reread", "Đọc lại sách yêu thích và kể lại truyện giúp trẻ hiểu và nhớ.", ["rr-readaloud", "psu-readtalk"]),
    ],
    "chef": [
        ("chef-hat", "Mũ đầu bếp giữ tóc không rơi vào món ăn.", ["cia-chef", "ehl-chef"]),
        ("chef-coat", "Áo hai hàng cúc thêm một lớp chống bỏng; áo trắng dễ thấy vết bẩn.", ["cia-chef", "ehl-chef"]),
        ("chef-scarf", "Khăn quàng cổ bảo vệ cổ khỏi bắn nóng và thấm mồ hôi.", ["cia-chef", "ehl-chef"]),
    ],
    "firefighter": [
        ("fire-gear", "Áo chữa cháy gồm nhiều lớp vải chịu nhiệt; toàn bộ đồ bảo hộ rất nặng.", ["mcmd-fire", "fdny-gear"]),
        ("fire-helmet", "Mũ bảo hộ che đầu khỏi vật rơi; khăn trùm bảo vệ đầu, cổ và tai.", ["mcmd-fire", "fdny-gear"]),
        ("fire-114", "Số cứu hỏa ở Việt Nam là 114.", ["gov-vn", "mfat-vn"]),
    ],
    "police": [
        ("police-job", "Công an giữ trật tự, hướng dẫn giao thông và giúp đỡ khi có sự cố.", ["pbs-police", "bens-police"]),
        ("police-badge", "Huy hiệu và đồng phục giúp mọi người nhận ra người sẵn sàng giúp đỡ.", ["pbs-police", "bens-police"]),
        ("police-113", "Số công an ở Việt Nam là 113.", ["gov-vn", "mfat-vn"]),
    ],
}

# part -> (term, callout, core, more, challenge, lead)   lead = first clause of the core clip
STEPS: dict[str, dict[str, tuple]] = {
    "fish": {
        "thân": ("thân", "Thân thon, cá thở bằng mang", "Thân cá thon dài và trơn nên cá lướt đi dễ dàng trong nước.",
                 "Cá thở bằng mang ở sau mắt. Nước chảy qua mang, cá lấy khí ô-xi trong nước để sống.",
                 "Con đoán xem cá thở ở đâu: ở mũi hay ở sau mắt?", "Đây là thân con cá."),
        "sọc": ("sọc", "Sọc màu trên thân cá", "Nhiều loài cá có sọc màu trên thân. Mỗi loài cá có màu và sọc riêng.",
                "Với một số loài cá, màu và sọc giúp cá nhận ra nhau hoặc ẩn mình giữa san hô và rong.",
                "Con đếm xem trên thân cá này có mấy sọc màu?", "Đây là những sọc màu trên thân cá."),
    },
    "elephant": {
        "mắt": ("mắt", "Mắt nhỏ trên cái đầu to", "Mắt voi nhỏ so với cái đầu to. Voi còn dùng vòi để ngửi và tai để nghe.",
                "Voi ngửi và nghe rất giỏi, nên voi biết có nước hay có bạn ở xa.",
                "Con nhìn xem, mắt voi to hay nhỏ so với cái đầu?", "Đây là mắt con voi."),
    },
    "doctor": {
        "áo choàng": ("áo choàng", "Áo choàng sạch khi khám bệnh",
                      "Bác sĩ làm việc ở bệnh viện và phòng khám, mặc áo choàng sạch khi khám bệnh.",
                      "Trước khi khám, bác sĩ rửa tay thật sạch để người bệnh không bị lây thêm bệnh. Ai đến khám cũng được an toàn.",
                      "Con thử rửa tay bằng xà phòng thật kỹ như bác sĩ nhé.", "Đây là áo choàng của bác sĩ."),
        "đầu": ("khuôn mặt", "Nhìn, hỏi và lắng nghe",
                "Bác sĩ nhìn kỹ, hỏi thăm và lắng nghe để biết con đau ở đâu.",
                "Con kể càng rõ, bác sĩ càng dễ tìm ra bệnh và giúp con khỏe lại.",
                "Con thử nói cho bác sĩ nghe: con thấy đau hay khó chịu ở đâu?", "Đây là khuôn mặt của bác sĩ."),
        "tóc": ("tóc", "Ai cũng có thể làm bác sĩ",
                "Ai cũng có thể làm bác sĩ, dù tóc ngắn hay tóc dài, là nam hay nữ.",
                "Bác sĩ phải học rất nhiều năm, làm việc cẩn thận và biết thương người bệnh.",
                "Lớn lên con muốn giúp mọi người bằng nghề gì?", "Đây là tóc của bác sĩ."),
        "mắt": ("mắt và miệng", "Nụ cười làm bạn bớt sợ",
                "Bác sĩ mỉm cười và nói nhẹ nhàng để bạn nhỏ bớt sợ khi đi khám.",
                "Bác sĩ nói trước mình sẽ làm gì, để bạn nhỏ hiểu và yên tâm.",
                "Con làm gì để bớt sợ khi đi khám?", "Đây là mắt và miệng của bác sĩ."),
        "cổ áo": ("cổ áo", "Mỗi bác sĩ giỏi một việc",
                  "Có nhiều loại bác sĩ: bác sĩ nhi khám cho trẻ em, bác sĩ răng chữa răng, bác sĩ mắt khám mắt.",
                  "Mỗi bác sĩ học kỹ một lĩnh vực. Khi cần, nhiều bác sĩ cùng giúp một người bệnh.",
                  "Răng của con đau thì con sẽ đến gặp bác sĩ nào?", "Đây là cổ áo của bác sĩ."),
        "ống nghe": ("ống nghe", "Ống nghe để nghe tim và phổi",
                     "Ống nghe giúp bác sĩ nghe tim đập và hơi thở trong phổi.",
                     "Bác sĩ đặt đầu ống nghe lên ngực. Tim khỏe đập đều, nghe như tiếng trống nhỏ: lub-dub.",
                     "Con áp tay lên ngực, đếm xem tim con đập thế nào nhé.", "Đây là ống nghe của bác sĩ."),
        "túi áo": ("túi áo", "Túi áo đựng bút và đồ nhỏ",
                   "Túi áo đựng bút và dụng cụ nhỏ để bác sĩ ghi lại và lấy ra nhanh khi cần.",
                   "Bác sĩ ghi lại bệnh tình để lần sau chữa cho đúng. Cần cấp cứu thì người lớn gọi 115.",
                   "Vì sao bác sĩ cần ghi chép lại?", "Đây là túi áo của bác sĩ."),
    },
    "teacher": {
        "áo": ("áo", "Giáo viên dạy ở lớp học",
               "Giáo viên làm việc ở trường, dạy các bạn chữ, số và nhiều điều hay.",
               "Giáo viên chuẩn bị bài từ trước để buổi học nào cũng vui và dễ hiểu.",
               "Con kể xem hôm nay ở lớp con đã học được điều gì?", "Đây là áo của giáo viên."),
        "đầu": ("khuôn mặt", "Nhìn và lắng nghe học sinh",
                "Giáo viên nhìn và lắng nghe để biết bạn nào cần được giúp.",
                "Bạn nào chưa hiểu, giáo viên giảng lại thật chậm cho đến khi bạn hiểu.",
                "Khi chưa hiểu bài, con giơ tay hỏi giáo viên nhé. Con thử giơ tay nào!", "Đây là khuôn mặt của giáo viên."),
        "tóc": ("tóc", "Ai cũng có thể làm giáo viên",
                "Ai cũng có thể làm giáo viên, dù là nam hay nữ, trẻ hay lớn tuổi.",
                "Giáo viên nào cũng kiên nhẫn, yêu trẻ và luôn học thêm điều mới.",
                "Con thích giáo viên của con ở điểm nào?", "Đây là tóc của giáo viên."),
        "mắt": ("mắt và miệng", "Nụ cười động viên học sinh",
                "Giáo viên mỉm cười và khen khi các bạn cố gắng.",
                "Lời khen đúng lúc giúp bạn nhỏ tự tin thử điều mới và không sợ sai.",
                "Con vừa cố gắng làm được điều gì? Con tự khen mình nhé.", "Đây là mắt và miệng của giáo viên."),
        "cổ áo": ("cổ áo", "Giáo viên làm gương",
                  "Giáo viên ăn mặc gọn gàng, nói năng lịch sự để làm gương cho học sinh.",
                  "Các bạn nhỏ học theo những gì mình thấy, nên giáo viên luôn cư xử đúng mực.",
                  "Con học được điều tốt nào từ giáo viên của con?", "Đây là cổ áo của giáo viên."),
        "sách": ("sách", "Sách có chữ và tranh",
                 "Giáo viên mở sách đọc và kể chuyện, giúp các bạn biết thêm nhiều từ mới.",
                 "Giáo viên vừa đọc vừa hỏi: con thấy gì trong tranh? Sách này có cái cây và bông hoa.",
                 "Con thích cuốn sách nào nhất? Con kể cho mình nghe nhé.", "Đây là cuốn sách của giáo viên."),
    },
    "chef": {
        "áo": ("áo đầu bếp", "Áo trắng giữ sạch trong bếp",
               "Đầu bếp làm việc trong bếp, mặc áo trắng để giữ sạch khi nấu ăn.",
               "Áo trắng dễ thấy vết bẩn nên đầu bếp biết lúc cần thay áo. Áo hai lớp cũng đỡ bỏng khi bị bắn nóng.",
               "Vì sao đầu bếp cần mặc quần áo thật sạch?", "Đây là áo của đầu bếp."),
        "mũ": ("mũ đầu bếp", "Mũ cao giữ tóc không rơi vào món",
               "Mũ đầu bếp giữ cho tóc không rơi vào món ăn.",
               "Mũ cao và trắng là dấu hiệu quen thuộc của người làm bếp. Giữ tóc gọn là cách giữ món ăn sạch.",
               "Vì sao tóc không được rơi vào thức ăn?", "Đây là mũ của đầu bếp."),
        "muôi": ("muôi (vá)", "Muôi múc canh và khuấy nồi",
                 "Muôi dùng để khuấy nồi và múc canh, múc súp.",
                 "Cán muôi dài giúp tay tránh xa hơi nóng. Nhờ đầu bếp, nhiều người có bữa ăn nóng, ngon và sạch.",
                 "Vì sao cán muôi lại dài?", "Đây là cái muôi của đầu bếp."),
    },
    "firefighter": {
        "áo": ("áo chữa cháy", "Áo nhiều lớp chịu nóng",
               "Lính cứu hỏa mặc áo nhiều lớp chịu nóng để bảo vệ cơ thể khi vào gần đám cháy.",
               "Cả bộ đồ rất nặng nhưng giúp lính cứu hỏa làm việc an toàn. Nhờ họ, đám cháy được dập tắt.",
               "Vì sao lính cứu hỏa cần áo đặc biệt?", "Đây là áo của lính cứu hỏa."),
        "mũ bảo hộ": ("mũ bảo hộ", "Mũ cứng bảo vệ đầu",
                      "Mũ bảo hộ cứng bảo vệ đầu khỏi vật rơi.",
                      "Mũ có vành rộng che gáy. Dưới mũ còn có khăn trùm bảo vệ đầu, cổ và tai.",
                      "Vì sao cần bảo vệ đầu?", "Đây là mũ bảo hộ của lính cứu hỏa."),
        "vòi nước": ("vòi nước", "Vòi dẫn nước dập lửa",
                     "Vòi nước dẫn nước từ xe cứu hỏa tới đám cháy.",
                     "Xe cứu hỏa chở bồn nước, vòi và thang. Nước làm lửa nguội và tắt đi.",
                     "Nước làm gì với ngọn lửa?", "Đây là vòi nước của lính cứu hỏa."),
        "tia nước": ("tia nước", "Tia nước dập tắt lửa",
                     "Tia nước phun mạnh ra để dập tắt ngọn lửa.",
                     "Lính cứu hỏa làm việc theo nhóm. Khi có cháy, người lớn gọi số 114.",
                     "Vì sao lính cứu hỏa làm việc theo nhóm?", "Đây là tia nước từ vòi."),
    },
    "police": {
        "áo": ("áo công an", "Đồng phục để mọi người nhận ra",
               "Đồng phục giúp mọi người dễ nhận ra công an khi cần giúp đỡ.",
               "Khi cần giúp, con tìm người mặc đồng phục như công an, cô bán hàng hay bảo vệ ở nơi đông người.",
               "Khi bị lạc, con tìm ai để nhờ giúp?", "Đây là áo của công an."),
        "đầu": ("khuôn mặt", "Công an nhìn và lắng nghe",
                "Công an nhìn và lắng nghe để giúp đúng người, đúng việc.",
                "Khi con kể rõ tên và nhà của mình, công an giúp con về với gia đình nhanh hơn.",
                "Con có nhớ tên bố mẹ mình không?", "Đây là khuôn mặt của công an."),
        "mũ": ("mũ", "Mũ có huy hiệu",
               "Mũ của công an có huy hiệu để mọi người nhận ra.",
               "Công an thường đứng làm việc ngoài đường, nên mũ giúp che nắng.",
               "Vì sao công an phải đứng ngoài trời lâu?", "Đây là mũ của công an."),
        "mắt": ("mắt và miệng", "Quan sát để giữ an toàn giao thông",
                "Công an quan sát xe cộ và người đi đường để giữ an toàn giao thông.",
                "Công an hướng dẫn xe đi đúng đường và giúp người đi bộ qua đường an toàn.",
                "Con nhìn trái, nhìn phải khi qua đường để làm gì?", "Đây là mắt và miệng của công an."),
        "huy hiệu": ("huy hiệu", "Huy hiệu như lời hứa giữ an toàn",
                     "Huy hiệu cho mọi người biết đây là công an, người luôn sẵn sàng giúp đỡ.",
                     "Huy hiệu như một lời hứa giữ an toàn cho mọi người. Khi cần giúp, người lớn gọi số 113.",
                     "Con thấy huy hiệu ở đâu trên áo?", "Đây là huy hiệu của công an."),
        "cà vạt": ("cà vạt", "Công an giúp nhiều việc",
                   "Công an giữ trật tự, hướng dẫn giao thông, giúp người bị lạc và giúp khi có sự cố.",
                   "Nhờ có công an, đường phố và xóm làng được an toàn hơn cho mọi người.",
                   "Con kể xem công an đã giúp ai mà con biết?", "Đây là cà vạt của công an."),
        "túi áo": ("túi áo", "Túi áo đựng sổ, bút",
                   "Túi áo đựng sổ và bút để công an ghi lại thông tin cần thiết.",
                   "Ghi chép giúp công an nhớ chính xác để giúp mọi người tốt hơn.",
                   "Vì sao ghi chép giúp ích khi làm việc?", "Đây là túi áo của công an."),
    },
}

OVERVIEW = {
    "doctor": {
        "what_vi": "Bác sĩ khám bệnh và chữa bệnh. Nhờ bác sĩ, người ốm mau khỏe và mọi người biết cách giữ gìn sức khỏe.",
        "safety_vi": "Chỉ uống thuốc khi người lớn đưa theo lời bác sĩ. Cần cấp cứu thì người lớn gọi số 115.",
    },
    "teacher": {
        "what_vi": "Giáo viên dạy chữ, dạy số và nhiều điều hay. Nhờ giáo viên, các bạn nhỏ lớn lên và hiểu biết thêm mỗi ngày.",
    },
    "chef": {
        "what_vi": "Đầu bếp chọn nguyên liệu, nấu chín và bày món ăn. Nhờ đầu bếp, nhiều người có bữa ăn ngon và sạch.",
    },
    "firefighter": {
        "what_vi": "Lính cứu hỏa dập lửa, cứu người và giúp mọi người an toàn. Nhờ họ, đám cháy được dập tắt trước khi lan rộng.",
        "safety_vi": "Khi có cháy, ra ngoài nhanh theo lối thoát hiểm, không trốn trong nhà. Số cứu hỏa là 114; người lớn sẽ gọi.",
    },
    "police": {
        "what_vi": "Công an giữ trật tự, hướng dẫn giao thông và giúp đỡ mọi người. Nhờ công an, đường phố và xóm làng được an toàn.",
        "safety_vi": "Nếu lạc người lớn, đứng yên tại chỗ và nhờ công an hoặc người bán hàng gần đó giúp. Số công an là 113.",
    },
}

CLOSING = {
    "doctor": {
        "ask_recall_vi": "Vì sao mọi người cần bác sĩ nhỉ?",
        "recap_vi": "Hôm nay con đã vẽ bác sĩ và biết: bác sĩ khám bệnh, ống nghe nghe tim, rửa tay sạch, giúp mọi người khỏe lại.",
        "say_vi": ["Con vẽ xong bác sĩ rồi!", "Con chỉ giúp mình ống nghe nào?", "Vì sao mọi người cần bác sĩ nhỉ?"],
    },
    "teacher": {
        "ask_find_vi": "Con chỉ giúp mình cuốn sách của giáo viên ở đâu nào?",
        "ask_recall_vi": "Vì sao chúng ta cần giáo viên nhỉ?",
        "recap_vi": "Hôm nay con đã vẽ giáo viên và biết: giáo viên dạy chữ, đọc sách, lắng nghe và khen các bạn nhỏ.",
        "say_vi": ["Con vẽ xong giáo viên rồi!", "Con chỉ giúp mình cuốn sách nào?", "Vì sao chúng ta cần giáo viên nhỉ?"],
    },
    "chef": {
        "ask_recall_vi": "Vì sao mọi người cần đầu bếp nhỉ?",
        "recap_vi": "Hôm nay con đã vẽ đầu bếp và biết: đầu bếp giữ sạch, nấu chín và làm bữa ăn ngon cho mọi người.",
        "say_vi": ["Con vẽ xong đầu bếp rồi!", "Con chỉ giúp mình cái muôi nào?", "Vì sao mọi người cần đầu bếp nhỉ?"],
    },
    "firefighter": {
        "ask_recall_vi": "Vì sao mọi người cần lính cứu hỏa nhỉ?",
        "recap_vi": "Hôm nay con đã vẽ lính cứu hỏa và biết: mũ bảo vệ đầu, vòi nước dập lửa, khi có cháy gọi 114.",
        "say_vi": ["Con vẽ xong lính cứu hỏa rồi!", "Con chỉ giúp mình vòi nước nào?", "Vì sao mọi người cần lính cứu hỏa nhỉ?"],
    },
    "police": {
        "ask_recall_vi": "Vì sao mọi người cần công an nhỉ?",
        "recap_vi": "Hôm nay con đã vẽ công an và biết: công an giữ trật tự, giúp người bị lạc, hướng dẫn giao thông.",
        "say_vi": ["Con vẽ xong công an rồi!", "Con chỉ giúp mình huy hiệu nào?", "Vì sao mọi người cần công an nhỉ?"],
    },
}

VIDEOS = {"train": {"bánh xe": ["train_bart"]}, "chef": {"muôi": ["chef_crab"]}, "police": {"áo": ["police_mers"]}, "firefighter": {"áo": ["fire_tokyo"], "vòi nước": ["fire_truck"]}}
CLEAR_VIDEOS = {"chef": ["áo"]}


def sentences(text: str) -> list[str]:
    return [piece.strip() for piece in re.split(r"(?<=[.!?])\s+", text.strip()) if piece.strip()]


def fit(label: str, clauses: list[str], problems: list[str]) -> list[str]:
    if len(clauses) > 3:
        problems.append(f"{label}: {len(clauses)} clauses")
    for clause in clauses:
        if len(clause) > 100:
            problems.append(f"{label}: clause {len(clause)} chars: {clause[:50]}")
    return clauses


def main() -> int:
    problems: list[str] = []
    for path in sorted(PACKS.glob("vi.*.pack.json")):
        pack = json.loads(path.read_text(encoding="utf-8"))
        sid = pack["subject_id"]
        for step in pack["steps"]:
            patch = STEPS.get(sid, {}).get(step["part"])
            if patch:
                term, callout, core, more, challenge, lead = patch
                step["term_vi"], step["callout_vi"] = term, callout
                step["knowledge"] = {"core_vi": core, "more_vi": more, "challenge_vi": challenge}
                where = f"{sid}/{step['part']}"
                if len(core) > 120 or len(more) > 220 or len(challenge) > 160 or len(callout) > 60:
                    problems.append(f"{where}: text length core={len(core)} more={len(more)} ch={len(challenge)} callout={len(callout)}")
                step["voice"] = {
                    "core": fit(where + " core", [lead, *sentences(core)], problems),
                    "more": fit(where + " more", sentences(more), problems),
                }
            if step["part"] in VIDEOS.get(sid, {}):
                step["videos"] = VIDEOS[sid][step["part"]]
            elif step["part"] in CLEAR_VIDEOS.get(sid, []):
                step.pop("videos", None)
        for key, value in OVERVIEW.get(sid, {}).items():
            pack["overview"][key] = value
        for key, value in CLOSING.get(sid, {}).items():
            pack["closing"][key] = value
            if key == "say_vi":
                fit(sid + " closing", value, problems)
        used = {src for _id, _text, srcs in FACTS[sid] for src in srcs}
        pack["sources"] = [
            {"id": key, "kind": "WEB_REFERENCE", "title": SRC[key][0], "url": SRC[key][1], "checked_on": CHECKED}
            for key in sorted(used)
        ]
        pack["facts"] = [{"id": fid, "text": text, "sources": list(dict.fromkeys(srcs))} for fid, text, srcs in FACTS[sid]]
        pack["kb"]["parts"] = [
            {"part": s["part"], "term_vi": s["term_vi"], "function_vi": s["callout_vi"], "extra_vi": s["knowledge"]["more_vi"][:160]}
            for s in pack["steps"]
        ]
        pack["kb"]["montessori"]["nomenclature_parts"] = [s["term_vi"] for s in pack["steps"]]
        path.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("wrote", path.name, len(pack["steps"]), "steps")
    for item in problems:
        print("PROBLEM", item)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
