# FEAT-109 decisions

- Items 1 to 5 of the gap note stay out: they need new backend routes.
- Item 9 (consent policy) is not built for real parents. The only policy the server offers is PLACEHOLDER_NOT_APPROVED with a SYNTHETIC_TEST scope, so a screen would ask a parent to accept text nobody approved. Left open until an approved policy exists.
- Item 10 (svg-catalog parent guides) was not started in this pass.
- Group names are not in the membership payload, so every group reads "Nhóm phụ huynh"; the crayon badge colour is the only tell between two groups. A name field on the backend would fix this.
- Notes use source_kind PARENT_ENTERED; support-needs text is sent as typed and the server's rejection of diagnosis-like text is shown to the parent in plain words.
- Corner radii follow the calm-design test (12, 20, full): chat bubbles use radius.s for the tail corner.
