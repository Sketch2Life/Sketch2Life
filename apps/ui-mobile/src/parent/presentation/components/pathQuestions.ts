// Draft prompts for an adult to ask after the last drawing step.
const questions = new Map([
  ['rv3.cat', 'Con đã thấy mèo nằm ngủ ở đâu?'],
  ['rv3.dog', 'Con từng nghe tiếng chó sủa ở đâu?'],
  ['rv3.fish', 'Con đã thấy cá bơi ở đâu?'],
  ['rv3.chicken', 'Con có thể bắt chước tiếng gà gáy không?'],
  ['rv3.elephant', 'Con đã thấy voi trong cuốn sách nào?'],
  ['rv3.car', 'Chiếc ô tô con thấy hôm nay có màu gì?'],
  ['rv3.bicycle', 'Con muốn đạp xe cùng ai?'],
  ['rv3.train', 'Con muốn đi tàu hỏa đến đâu?'],
  ['rv3.boat', 'Con đã thấy thuyền ở đâu?'],
  ['rv3.airplane', 'Con muốn đi máy bay cùng ai?'],
  ['rv3.doctor', 'Khi đi khám, con thấy bác sĩ dùng gì để nghe tim?'],
  ['rv3.teacher', 'Ở lớp, con thích nghe cô hay thầy kể chuyện gì?'],
  ['rv3.police_officer', 'Con đã thấy cô chú công an ở đâu?'],
  ['rv3.firefighter', 'Con từng thấy xe cứu hỏa ở đâu?'],
  ['rv3.chef', 'Ở nhà, con thích cùng người lớn nấu món gì?'],
]);

export function pathQuestion(packKey?: string) {
  return packKey ? questions.get(packKey) : undefined;
}
