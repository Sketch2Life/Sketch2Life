# Teacher: importing a lesson document

Status: in progress (FEAT-114 part E, approval revision 5). Presentation and a static template only.

## What it does
A teacher attaches a PDF, DOCX or PPTX (at most 25 MB) to a lesson. The backend extracts text deterministically and proposes values for the lesson fields. The teacher reviews the proposal before anything enters the lesson. Nothing is applied automatically.

## Where it lives
- Inside the lesson detail page, section "Tài liệu nguồn" (the lesson is already known, so there is no lesson picker).
- The standalone page `/teacher/t03-document-import-review` stays available and shows the same flow with a lesson picker.

## Sample Word template
`apps/web/public/templates/mau-giao-an.docx` (link "Tải mẫu giáo án (.docx)"). One label per line, label first, then a colon and the value. Multi-line values are read until the next label.

| Label in the template | Lesson field |
| --- | --- |
| Tên giáo án | title |
| Chủ đề | topic |
| Mục tiêu | objectives (one per line, bullets removed, at most 12) |
| Đối tượng vẽ | drawing subject |
| Các bước vẽ | drawing steps |
| Ghi chú kiến thức | subject learning notes |
| Định hướng kịch bản | script direction |

The template was run through `DeterministicLessonDocumentParser`; all seven fields were extracted, and the guidance table and bullet text add nothing to them (the parser appends unlabelled lines to the field above, so guidance sits before the first label or behind an unknown label). Activities are never extracted and always need teacher review.

## Not changed
No API, permission, retention or data-flow change. SRS role documents are not edited by this feature; updating the Teacher role text is a separate owner decision.

The template has a how-to section, a filled example for each of the seven fields, and a removable guidance table (what to write, with an example). Keep example lines free of the labels in the table above, otherwise they would override the real field.
