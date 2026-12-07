import runner from "../assets/import-runner.gif";
import runnerStill from "../assets/import-runner-static.png";
import "../styles/admin-import-runner.css";

/** Decorative character that runs along the sample-import progress bar. */
export function ImportRunner({ done, total }: { done: number; total: number }) {
  const ratio = Math.min(1, Math.max(0, done / Math.max(1, total)));
  return (
    <div className="pa-svg-runner" aria-hidden="true">
      <picture style={{ left: `${ratio * 100}%`, transform: `translateX(-${ratio * 100}%)` }}>
        <source media="(prefers-reduced-motion: reduce)" srcSet={runnerStill} />
        <img src={runner} alt="" />
      </picture>
    </div>
  );
}
