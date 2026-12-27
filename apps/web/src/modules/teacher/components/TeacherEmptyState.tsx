import { Inbox } from "lucide-react";
import type { ComponentProps } from "react";
import { EmptyState } from "../../../shared/ui";

/** A quiet, consistent empty-list marker for the teacher workspace. */
export function TeacherEmptyState(props: ComponentProps<typeof EmptyState>) {
  return (
    <EmptyState
      {...props}
      className={["teacher-empty-state", props.className].filter(Boolean).join(" ")}
      illustration={props.illustration ?? <Inbox size={24} strokeWidth={1.7} />}
    />
  );
}
