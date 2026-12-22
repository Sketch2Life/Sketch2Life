import { DECK_THEMES, lineCount, type DeckThemeId } from "./canvasDecks";
import { canvas, photoSpot, rect, text } from "./canvasTemplates";
import type { CanvasBlock, CanvasElement, CanvasShape, CanvasShapeKind } from "./canvasTypes";

type SketchPart = [kind: CanvasShapeKind, x: number, y: number, w: number, h: number, rotation?: number];

interface LessonStep {
  title: string;
  instruction: string;
  note: string;
  parts: SketchPart[];
}

interface LessonRecipe {
  id: string;
  title: string;
  topic: string;
  summary: string;
  themeId: DeckThemeId;
  observation: string;
  observeNote: string;
  steps: [LessonStep, LessonStep, LessonStep];
  finish: string;
  colors: [string, string, string];
  questions: [string, string];
  reviewNote: string;
}

const r1 = (value: number): number => Math.round(value * 10) / 10;
/** A straight stroke between two points, as a LINE box rotated about its centre. */
const seg = (x1: number, y1: number, x2: number, y2: number): SketchPart => {
  const len = Math.hypot(x2 - x1, y2 - y1);
  const cx = (x1 + x2) / 2;
  const cy = (y1 + y2) / 2;
  return ["LINE", r1(cx - len / 2), r1(cy - 4), r1(len), 8, r1((Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI)];
};
/** A curve drawn as short strokes along a circular arc (angles in degrees, y grows downward). */
const arc = (cx: number, cy: number, r: number, from: number, to: number, count: number): SketchPart[] => {
  const at = (i: number): [number, number] => {
    const angle = ((from + ((to - from) * i) / count) * Math.PI) / 180;
    return [cx + r * Math.cos(angle), cy + r * Math.sin(angle)];
  };
  return Array.from({ length: count }, (_, i) => seg(...at(i), ...at(i + 1)));
};

// Each step lists the WHOLE picture so far (not just what is new), so a later step never
// draws a second outline over an earlier shape: a shape is either kept as is or not listed.
const catHead: SketchPart[] = [["ELLIPSE", 135, 75, 210, 190]];
const catFace: SketchPart[] = [...catHead, ["TRIANGLE", 145, 24, 75, 62, -12], ["TRIANGLE", 260, 24, 75, 62, 12], ["ELLIPSE", 188, 140, 25, 30], ["ELLIPSE", 262, 140, 25, 30], ["TRIANGLE", 222, 174, 35, 26, 180]];
const fishBody: SketchPart[] = [["ELLIPSE", 105, 107, 255, 150]];
const fishTail: SketchPart[] = [...fishBody, ["TRIANGLE", 340, 128, 108, 112, -90]];
const houseWall: SketchPart[] = [["RECT", 145, 142, 184, 184]];
const houseRoof: SketchPart[] = [...houseWall, ["TRIANGLE", 119, 47, 236, 95]];
const treeTrunk: SketchPart[] = [seg(221, 160, 221, 321), seg(268, 160, 268, 321), seg(221, 321, 268, 321)];
const treeBranches: SketchPart[] = [...treeTrunk, seg(232, 160, 180, 95), seg(258, 160, 310, 92)];
const sunDisc: SketchPart[] = [["ELLIPSE", 174, 106, 144, 144]];
const sunRays: SketchPart[] = [...sunDisc, ["LINE", 223, 63, 47, 9, 90], ["LINE", 223, 285, 47, 9, 90], ["LINE", 110, 173, 53, 9], ["LINE", 330, 173, 53, 9], ["LINE", 144, 92, 43, 9, 45], ["LINE", 310, 92, 43, 9, -45], ["LINE", 144, 255, 43, 9, -45], ["LINE", 310, 255, 43, 9, 45]];
const appleBody: SketchPart[] = [["ELLIPSE", 125, 100, 230, 195]];
const appleLeaf: SketchPart[] = [...appleBody, seg(240, 104, 250, 56), ["ELLIPSE", 258, 44, 82, 34, -20]];

const recipes: LessonRecipe[] = [
  {
    id: "cat", title: "Vẽ con mèo", topic: "Con mèo", themeId: "sun",
    summary: "Ghép hình tròn và tam giác để vẽ một chú mèo.",
    observation: "Con tìm hai tai nhọn nhé. Đuôi mèo nằm ở phía nào?",
    observeNote: "Chọn ảnh mèo nhìn rõ cả hai tai và đuôi. Cho trẻ chỉ vào từng bộ phận.",
    steps: [
      { title: "Vẽ đầu", instruction: "Vẽ một hình tròn làm đầu mèo. Chừa chỗ ở trên để vẽ tai. Con nhớ vẽ nhẹ tay nhé.", note: "Cho trẻ dùng ngón tay vẽ một vòng tròn trong không khí trước.", parts: catHead },
      { title: "Thêm tai và mặt", instruction: "Vẽ hai tai nhọn trên đầu. Thêm hai mắt tròn và một mũi nhỏ. Hai tai nên to bằng nhau nhé.", note: "Chỉ hai vị trí trên đỉnh đầu và làm mẫu một tai. Mời trẻ tự vẽ tai còn lại.", parts: catFace },
      { title: "Vẽ thân và đuôi", instruction: "Vẽ một thân bầu dục dưới đầu. Thêm chân ngắn, râu và đuôi dài. Đuôi có thể cong lên hoặc buông xuống.", note: "Cho trẻ chỉ chỗ nối đầu với thân. Chấp nhận số vệt râu và tư thế đuôi khác mẫu.", parts: [...catFace, ["ELLIPSE", 180, 262, 170, 72], seg(222, 328, 214, 358), seg(300, 331, 308, 358), seg(343, 305, 411, 253), seg(184, 186, 118, 174), seg(184, 198, 122, 208), seg(292, 186, 358, 174), seg(292, 198, 354, 208)] },
    ],
    finish: "Tô lông mèo bằng màu con thích. Con có thể thêm vài vệt sọc.",
    colors: ["#F59E0B", "#A16207", "#6B7280"],
    questions: ["Con dùng hình gì để vẽ tai mèo?", "Con đã thêm đuôi vào chỗ nào?"],
    reviewNote: "Mời hai trẻ giơ tranh lên và chỉ hình tam giác trên tai. Hỏi cả lớp còn thấy hình gì khác.",
  },
  {
    id: "fish", title: "Vẽ con cá", topic: "Con cá", themeId: "sky",
    summary: "Vẽ thân cá bầu dục, rồi thêm đuôi, vây và bong bóng.",
    observation: "Thân cá dài và tròn. Con tìm mắt cá rồi chỉ sang phía đuôi nhé.",
    observeNote: "Chọn ảnh cá nhìn ngang. Dùng tay làm động tác đuôi quẫy trước khi vẽ.",
    steps: [
      { title: "Vẽ thân", instruction: "Vẽ một hình bầu dục nằm ngang. Chừa chỗ cho đuôi ở một đầu. Con vẽ chậm một vòng liền nét nhé.", note: "Vẽ hình bầu dục chậm để trẻ thấy nét dài hơn vòng tròn thế nào.", parts: fishBody },
      { title: "Gắn đuôi", instruction: "Vẽ một hình tam giác sát thân cá. Cho đầu nhọn của tam giác chạm vào thân. Con nhớ vẽ nhẹ tay nhé.", note: "Xoay một miếng giấy hình tam giác để trẻ thấy đầu nhọn có thể quay sang bên.", parts: fishTail },
      { title: "Thêm mặt và vây", instruction: "Vẽ một mắt tròn ở đầu bên kia. Thêm một nét miệng nhỏ và hai chiếc vây. Hai vây nên nhỏ thôi nhé.", note: "Cho trẻ dùng ngón trỏ tìm đầu cá trước khi đặt mắt. Gợi ý vây như chiếc lá nhỏ.", parts: [...fishTail, ["ELLIPSE", 145, 155, 25, 25], ["LINE", 118, 194, 34, 9, 12], ["TRIANGLE", 208, 57, 82, 58, 12], ["TRIANGLE", 217, 245, 60, 45, 165]] },
    ],
    finish: "Tô thân cá bằng màu con thích. Thêm vài bong bóng trước miệng cá.",
    colors: ["#0284C7", "#14B8A6", "#FB923C"],
    questions: ["Hình tam giác nằm ở đâu trên cá?", "Bong bóng ở gần đầu hay gần đuôi?"],
    reviewNote: "Cho trẻ dùng tay chỉ hướng bơi. Khen cách các em đặt mắt và đuôi ở hai phía.",
  },
  {
    id: "house", title: "Vẽ ngôi nhà", topic: "Ngôi nhà", themeId: "sand",
    summary: "Ghép hình vuông, tam giác và chữ nhật thành một ngôi nhà.",
    observation: "Con chỉ mái ở trên và tường ở dưới. Tìm cửa để người đi vào nhà.",
    observeNote: "Chọn ảnh nhà có mái tam giác và cửa nhìn rõ. Cho trẻ nói nhà mình có điểm gì giống ảnh.",
    steps: [
      { title: "Vẽ tường", instruction: "Vẽ một hình vuông lớn làm tường nhà. Chừa chỗ phía trên cho mái. Con nhớ vẽ nhẹ tay nhé.", note: "Cho trẻ đếm bốn cạnh. Nhắc các em để hình vuông ở gần giữa tờ giấy.", parts: houseWall },
      { title: "Đặt mái", instruction: "Vẽ một hình tam giác lên trên tường. Để đáy mái chạm vào cạnh trên của tường. Mái nên rộng hơn tường một chút.", note: "Đặt một mảnh tam giác bằng giấy lên hình vuông để trẻ thấy hai cạnh gặp nhau.", parts: houseRoof },
      { title: "Thêm cửa", instruction: "Vẽ một cửa cao để bước vào nhà. Thêm hai cửa sổ nhỏ ở hai bên. Con có thể vẽ thêm tay nắm cửa tròn.", note: "Chỉ cạnh dưới của tường để trẻ biết cửa ra vào chạm đất. Để trẻ tự chọn số cửa sổ.", parts: [...houseRoof, ["RECT", 208, 239, 59, 87], ["RECT", 158, 190, 45, 46], ["RECT", 271, 190, 45, 46], ["ELLIPSE", 243, 278, 9, 9]] },
    ],
    finish: "Chọn hai màu cho mái và tường. Vẽ thêm một lối đi tới cửa.",
    colors: ["#B91C1C", "#F59E0B", "#0284C7"],
    questions: ["Hình gì làm thành mái nhà?", "Con sẽ bước qua cửa nào để vào nhà?"],
    reviewNote: "Mời trẻ gọi tên hình trên tranh của mình và chỉ đường đi từ mép giấy đến cửa.",
  },
  {
    id: "tree", title: "Vẽ cái cây", topic: "Cái cây", themeId: "mint",
    summary: "Vẽ thân cây, thêm cành rồi làm một tán lá tròn.",
    observation: "Thân cây mọc lên từ đất. Con nhìn xem lá nằm quanh những cành nào.",
    observeNote: "Dùng ảnh cây đứng riêng để trẻ phân biệt thân, cành và tán. Nếu có thể, cho trẻ nhìn cây ngoài cửa sổ.",
    steps: [
      { title: "Vẽ thân cây", instruction: "Vẽ hai nét đứng gần nhau. Nối hai nét ở dưới để làm gốc cây. Phần trên thân cây cứ để hở nhé.", note: "Mời trẻ chỉ mép dưới của tờ giấy, nơi cây sẽ đứng.", parts: treeTrunk },
      { title: "Thêm cành", instruction: "Vẽ vài nét xiên từ miệng thân cây. Để đầu các cành hướng lên trên. Con vẽ cành thật nhẹ tay nhé.", note: "Cho trẻ xòe tay như những cành cây. Vẽ hai cành mẫu hướng về hai bên.", parts: treeBranches },
      { title: "Vẽ tán lá", instruction: "Vẽ một vòng cong lớn bao quanh đầu các cành. Vòng cong này là tán lá của cây. Con vẽ tán thật to nhé.", note: "Khuyến khích trẻ vẽ tán lớn đủ che đầu cành và chọn tán tròn hoặc xòe.", parts: [...treeBranches, ["ELLIPSE", 95, 10, 300, 150]] },
    ],
    finish: "Tô nâu cho thân và chọn màu lá con thích. Vẽ cỏ dưới gốc cây.",
    colors: ["#92400E", "#16A34A", "#65A30D"],
    questions: ["Con vẽ thân cây bằng nét gì?", "Con vẽ lá ở gần gốc hay quanh cành?"],
    reviewNote: "Cho trẻ chỉ một cành rồi lần theo cành về thân. Hỏi tại sao hai cái cây có thể có tán khác nhau.",
  },
  {
    id: "sun", title: "Vẽ ông mặt trời", topic: "Ông mặt trời", themeId: "sun",
    summary: "Vẽ mặt trời bằng hình tròn và các tia nắng tỏa ra.",
    observation: "Con tìm vòng tròn trong hình. Tia nắng trên tranh đi từ vòng tròn ra ngoài.",
    observeNote: "Dùng ảnh hoặc tranh đã chuẩn bị. Nhắc trẻ chỉ nhìn hình mẫu và tránh nhìn thẳng vào mặt trời.",
    steps: [
      { title: "Vẽ vòng tròn", instruction: "Vẽ một vòng tròn ở gần giữa tờ giấy. Chừa chỗ xung quanh cho các tia nắng. Con nhớ vẽ nhẹ tay nhé.", note: "Cho trẻ đặt tay quanh vòng tròn mẫu để ước lượng khoảng trống cho tia.", parts: sunDisc },
      { title: "Vẽ tia nắng", instruction: "Vẽ những nét ngắn chỉ ra ngoài vòng tròn. Quay giấy một chút khi muốn vẽ tia ở phía khác. Các tia nên dài bằng nhau.", note: "Làm mẫu tia trên, dưới, trái và phải trước. Số tia của trẻ có thể khác nhau.", parts: sunRays },
      { title: "Thêm nụ cười", instruction: "Vẽ hai mắt tròn nhỏ trong vòng tròn. Thêm một nét cong như chiếc võng để làm miệng cười. Miệng đặt dưới hai mắt nhé.", note: "Mời trẻ làm mặt cười rồi chỉ vị trí mắt và miệng. Trẻ có thể chọn một nét mặt khác.", parts: [...sunRays, ["ELLIPSE", 208, 154, 20, 20], ["ELLIPSE", 264, 154, 20, 20], ...arc(246, 184, 38, 25, 155, 6)] },
    ],
    finish: "Tô vàng cho mặt trời và tô cam cho tia nắng. Con có thể vẽ thêm một đám mây.",
    colors: ["#FACC15", "#F97316", "#38BDF8"],
    questions: ["Các tia nắng tỏa về phía nào?", "Con đã để chỗ cho tia nắng ở đâu?"],
    reviewNote: "Cho trẻ chỉ một tia rồi đưa tay theo hướng tỏa ra. Nhắc lại cách quan sát mặt trời an toàn.",
  },
  {
    id: "apple", title: "Vẽ quả táo", topic: "Quả táo", themeId: "berry",
    summary: "Vẽ quả táo tròn rồi thêm cuống, lá và đốm sáng.",
    observation: "Táo tròn và có một cuống nhỏ ở trên. Con thấy chiếc lá ở đâu?",
    observeNote: "Dùng ảnh quả táo nguyên có cuống và lá. Nếu có quả thật, xoay chậm cho trẻ nhìn từ nhiều phía.",
    steps: [
      { title: "Vẽ thân quả", instruction: "Vẽ một hình tròn hơi dẹt làm quả táo. Chừa chỗ ở trên cho cuống và lá. Con vẽ liền một nét nhé.", note: "Dùng ngón tay lần quanh quả thật hoặc hình mẫu. Cho trẻ vẽ liền nét theo tốc độ của mình.", parts: appleBody },
      { title: "Thêm cuống và lá", instruction: "Vẽ một cuống ngắn ở đỉnh quả. Vẽ một chiếc lá nhỏ bên cạnh cuống. Con nhớ vẽ nhẹ tay nhé.", note: "Chỉ nơi chiếc lá nối vào cuống. Cho trẻ nghiêng lá sang bên mình thích.", parts: appleLeaf },
      { title: "Thêm đốm sáng", instruction: "Vẽ một đốm sáng nhỏ trên vỏ quả. Khi tô màu, con chừa đốm này để trống. Đốm sáng làm quả táo bóng hơn đấy.", note: "Chỉ nơi ánh sáng chiếu vào quả thật. Trẻ có thể đặt đốm sáng ở bên trái hoặc bên phải.", parts: [...appleLeaf, ["ELLIPSE", 168, 140, 34, 62, 20]] },
    ],
    finish: "Chọn màu đỏ, vàng hoặc xanh cho quả táo. Chừa một đốm sáng nhỏ trên vỏ.",
    colors: ["#DC2626", "#EAB308", "#65A30D"],
    questions: ["Cuống táo nằm ở chỗ nào?", "Con đã dùng màu gì cho vỏ quả?"],
    reviewNote: "Mời trẻ chỉ cuống, chiếc lá và đốm sáng trên tranh. Hỏi quả táo thật có nhất thiết cùng màu với tranh không.",
  },
];

type Box = { x: number; y: number; w: number; h: number };

/** Bounding box of the rotated parts, in sketch coordinates. */
function bounds(parts: SketchPart[]): Box {
  const xs: number[] = [];
  const ys: number[] = [];
  for (const [, x, y, w, h, rotation = 0] of parts) {
    const angle = (rotation * Math.PI) / 180;
    for (const [dx, dy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      const px = (dx * w) / 2;
      const py = (dy * h) / 2;
      xs.push(x + w / 2 + px * Math.cos(angle) - py * Math.sin(angle));
      ys.push(y + h / 2 + px * Math.sin(angle) + py * Math.cos(angle));
    }
  }
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
}

/**
 * Draw parts centred in a panel. `fit` is the picture the scale and centre are taken from
 * (the finished drawing), so every step of a lesson shows the picture at the same size and place.
 */
function sketch(parts: SketchPart[], fit: SketchPart[], panel: Box, ink: string, maxScale = 1.2): CanvasShape[] {
  const box = bounds(fit);
  const margin = 30;
  const scale = Math.min(maxScale, (panel.w - 2 * margin) / box.w, (panel.h - 2 * margin) / box.h);
  const left = panel.x + (panel.w - box.w * scale) / 2 - box.x * scale;
  const top = panel.y + (panel.h - box.h * scale) / 2 - box.y * scale;
  return parts.map(([shape, px, py, w, h, rotation = 0]) => ({
    ...rect({ x: Math.round(left + px * scale), y: Math.round(top + py * scale), w: Math.round(w * scale), h: Math.round(h * scale) }, "none", 0, ink, 5),
    shape, rotation,
  }));
}

/** Largest size (down to `min`) at which the text fits its box with a little spare room. */
const fitSize = (value: string, box: Box, sizes: number[]): number =>
  sizes.find((size) => lineCount(value, size, box.w) * size * 1.3 <= box.h * 0.92) ?? sizes[sizes.length - 1];

function build(recipe: LessonRecipe): CanvasBlock[] {
  const theme = DECK_THEMES.find(({ id }) => id === recipe.themeId) ?? DECK_THEMES[0];
  // Every slide: a colour band along the top; a heading slide also gets a short accent line under its title.
  const band = () => rect({ x: 0, y: 0, w: 1280, h: 18 }, theme.primary, 0);
  const heading = (label: string): CanvasElement[] => [
    text({ x: 64, y: 54, w: 1152, h: 92 }, label, { size: 56, bold: true }), rect({ x: 64, y: 142, w: 120, h: 8 }, theme.accent, 4)];
  const full = recipe.steps[2].parts;
  const say = (box: Box, value: string, sizes: number[]) => text(box, value, { size: fitSize(value, box, sizes) });
  // Three different arrangements so the step slides do not look like copies of each other.
  const stepLayouts: Array<(step: LessonStep, parts: SketchPart[]) => CanvasElement[]> = [
    // 1: words on the left, drawing on the right
    ({ instruction }, parts) => {
      const panel = { x: 602, y: 168, w: 608, h: 462 };
      return [say({ x: 64, y: 200, w: 500, h: 400 }, instruction, [42, 40, 38, 36, 34]), rect(panel, theme.surface, 24), ...sketch(parts, full, panel, theme.ink)];
    },
    // 2: big drawing with a caption bar underneath
    ({ instruction }, parts) => {
      const panel = { x: 160, y: 150, w: 960, h: 400 };
      return [rect(panel, theme.surface, 24), ...sketch(parts, full, panel, theme.ink, 1.3), rect({ x: 64, y: 572, w: 1152, h: 128 }, theme.surface, 24), say({ x: 92, y: 580, w: 1096, h: 112 }, instruction, [34, 32, 30, 28])];
    },
    // 3: words along the top, drawing at the bottom centre
    ({ instruction }, parts) => {
      const panel = { x: 260, y: 306, w: 760, h: 394 };
      return [say({ x: 64, y: 156, w: 1152, h: 134 }, instruction, [38, 36, 34, 32]), rect(panel, theme.surface, 24), ...sketch(parts, full, panel, theme.ink)];
    },
  ];
  const coverPanel = { x: 665, y: 122, w: 530, h: 470 };
  const slides: CanvasBlock[] = [
    canvas(theme.bg, [
      text({ x: 88, y: 170, w: 560, h: 190 }, recipe.title, { size: 72, bold: true }),
      rect({ x: 88, y: 370, w: 140, h: 10 }, theme.accent),
      text({ x: 88, y: 414, w: 540, h: 200 }, recipe.summary, { size: 34 }),
      rect(coverPanel, theme.surface, 32),
      ...sketch(full, full, coverPanel, theme.ink, 1.15),
    ]),
    canvas(theme.bg, [
      ...heading("Quan sát"),
      ...photoSpot({ x: 64, y: 165, w: 648, h: 478 }, { label: "Bấm để chọn ảnh", size: 32, fill: theme.surface }),
      text({ x: 754, y: 250, w: 444, h: 300 }, recipe.observation, { size: 45 }),
    ]),
    ...recipe.steps.map((step, index) => canvas(theme.bg, [
      ...heading(`Bước ${index + 1}: ${step.title}`),
      ...stepLayouts[index](step, step.parts),
    ])),
    canvas(theme.bg, [
      text({ x: 96, y: 52, w: 1088, h: 90 }, "Tô màu", { size: 56, bold: true, align: "center" }),
      text({ x: 190, y: 154, w: 900, h: 178 }, recipe.finish, { size: 42, align: "center" }),
      ...recipe.colors.map((color, index) => ({
        ...rect({ x: 390 + index * 190, y: 365 + (index % 2) * 62, w: 120, h: 120 }, color, 60),
        shape: "ELLIPSE" as const,
      })),
    ]),
    canvas(theme.bg, [
      text({ x: 108, y: 64, w: 1064, h: 90 }, "Cùng ôn lại", { size: 56, bold: true }),
      ...recipe.questions.flatMap((question, index) => {
        const x = 108 + index * 550;
        return [
          rect({ x, y: 200, w: 514, h: 356 }, theme.surface, 30),
          text({ x: x + 38, y: 285, w: 438, h: 220 }, question, { size: 42, bold: true }),
        ];
      }),
    ]),
  ];
  // The band goes last: it never covers anything, and the first element still sets each slide's layout.
  return slides.map((slide) => ({ ...slide, elements: [...slide.elements, band()] }));
}

export const READY_LESSONS = recipes.map((recipe) => ({
  id: recipe.id,
  title: recipe.title,
  topic: recipe.topic,
  summary: recipe.summary,
  themeId: recipe.themeId,
  ageHint: "4–6 tuổi",
  slideCount: 7,
  notes: [
    "Chuẩn bị giấy và bút chì màu. Hỏi trẻ đã thấy hình mẫu ở đâu và cho trẻ xem dụng cụ.",
    recipe.observeNote,
    ...recipe.steps.map(({ note }) => note),
    "Cho trẻ thử màu trên giấy nháp rồi tự chọn. Mời trẻ nói một câu về màu vừa chọn.",
    recipe.reviewNote,
  ],
  build: () => build(recipe),
}));

export function buildReadyLesson(id: string): CanvasBlock[] {
  return READY_LESSONS.find((lesson) => lesson.id === id)?.build() ?? [];
}
