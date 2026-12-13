/** Linear rescaling for orientation only, not an official equivalence or eligibility input. */
export function proportionalGpaPreview(grade:string, scale:string):number|null {
  if (grade.trim()==="" || scale.trim()==="") return null;
  const g=Number(grade), s=Number(scale);
  if (![4,7,10,100].includes(s) || !Number.isFinite(g) || g<0 || g>s) return null;
  return g/s*7;
}
