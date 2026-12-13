import type { EligibilityCondition } from "../components/EligibilityTree";

export type CourseworkAssessment = {
  evaluationPerformed: boolean;
  status?: string;
  evidenceAudit?: { evidence_status?: string };
  conditions: EligibilityCondition[];
};

// Only ask for details when a vetted evaluated rule specifically needs them.
// An unknown result for an unrelated reason is not a coursework request.
export function hasVerifiedCourseworkGap(item: CourseworkAssessment): boolean {
  if (!item.evaluationPerformed ||
      item.evidenceAudit?.evidence_status !== "ready" ||
      item.status === "satisfied" || item.status === "violated") return false;

  function walk(nodes: EligibilityCondition[]): boolean {
    return nodes.some((node) => {
      // Never ask for a missing operand in an already resolved OR, AND,
      // or an inapplicable conditional branch. Use the Prolog node status.
      if (node.status !== "unknown" || node.applicability === "not_applicable") return false;
      if (node.operator === "conditional" && node.applicability === "unknown") {
        return walk((node.children ?? []).slice(0, 1));
      }
      if (node.field === "completed_subject_credits" &&
          node.status === "unknown" &&
          (node.actual === null || node.actual === undefined)) return true;
      return walk(node.children ?? []);
    });
  }
  return walk(item.conditions);
}
