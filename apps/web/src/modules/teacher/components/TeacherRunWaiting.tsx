import { useEffect, useState } from "react";

const lines = ["Cùng ngắm bức tranh trong lúc chờ nhé.", "Mỗi câu chuyện đều có điều thú vị riêng.", "Những ý tưởng đang dần kết nối với nhau."];

export function TeacherRunWaiting({ text }: { text: string }) {
  const [line, setLine] = useState(0);
  useEffect(() => {
    const timer = window.setInterval(() => setLine((value) => (value + 1) % lines.length), 8000);
    return () => window.clearInterval(timer);
  }, []);
  return <div className="s2l-note tp-run-waiting" role="status">
    <span className="tp-crayon-dots" aria-hidden="true"><i /><i /><i /></span>
    <span>{text}<small aria-hidden="true">{lines[line]}</small></span>
  </div>;
}
