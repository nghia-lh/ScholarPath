import { proportionalGpaPreview } from "../utils/gpaPreview";
export default function GpaScalePreview({grade,scale}:{grade:string;scale:string}) {
  const estimate=proportionalGpaPreview(grade,scale);
  if(estimate===null) return null;
  return <p className="field-hint"><strong>Proportional scale-7 preview: {estimate.toFixed(2)}/7.</strong> {Number(scale)===7 ? "Same numerical scale; institution rules still apply." : "Arithmetic only, not a university GPA equivalence."} Never used to decide eligibility.</p>;
}
