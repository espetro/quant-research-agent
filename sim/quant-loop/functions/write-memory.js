const approved = $ref.revieweragent.approved === true
const response = await fetch($ref.start.backtestapi + '/memory', {
  method: 'POST',
  headers: { 'content-type': 'application/json' },
  body: JSON.stringify({
    round: Number($ref.researchrounds.index || 0) + 1,
    metrics: {
      train: $ref.runbacktest.result.train || null,
      oos: $ref.runbacktest.result.oos || null,
      paper: $ref.runpapertrade.result.metrics || null,
    },
    verdict: approved ? 'approved' : 'rejected',
    lesson: $ref.revieweragent.lesson || $ref.revieweragent.feedback,
    metadata: {
      hypothesis: $ref.researchagent.hypothesis,
      feedback: $ref.revieweragent.feedback,
      revision: $ref.variable.revision,
    },
  }),
})
if (!response.ok) {
  throw new Error('memory write failed with status ' + response.status)
}
return await response.json()
