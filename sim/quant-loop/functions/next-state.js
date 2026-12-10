return {
  approved: $ref.revieweragent.approved === true,
  feedback: $ref.revieweragent.feedback || 'Revise with simpler, more robust logic.',
  revision: Number($ref.variable.revision || 0) + 1,
}
