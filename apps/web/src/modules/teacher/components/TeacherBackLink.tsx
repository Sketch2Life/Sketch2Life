import { ArrowLeft } from "lucide-react";
import { Link, useInRouterContext } from "react-router-dom";

export function TeacherBackLink({ to, label }: { to: string; label: string }) {
  const inRouter = useInRouterContext();
  const content = <><ArrowLeft size={16} aria-hidden="true" />{label}</>;
  const className = "s2l-button is-ghost teacher-back-link";
  return inRouter ? <Link className={className} to={to}>{content}</Link> : <a className={className} href={to}>{content}</a>;
}
