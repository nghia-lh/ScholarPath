import type { EligibilityCondition } from "../components/EligibilityTree";

export type CourseworkAssessment = {
  evaluationPerformed: boolean;
  evidenceAudit?: { evidence_status?: string };
  conditions: EligibilityCondition[];
};

// Only ask for details when a vetted evaluated rule specifically needs them.
// An unknown result for an unrelated reason is not a coursework request.
export function hasVerifiedCourseworkGap(item: CourseworkAssessment): boolean {
  if (!item.evaluationPerformed ||
      item.evidenceAudit?.evidence_status !== "ready") return false;

  function walk(nodes: EligibilityCondition[]): boolean {
    return nodes.some((node) => {
      if (node.field === "completed_subject_credits" &&
          node.status === "unknown" &&
          (node.actual === null || node.actual === undefined)) return true;
      return walk(node.children ?? []);
    });
  }
  return walk(item.conditions);
}
