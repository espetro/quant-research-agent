const response = await fetch($ref.start.backtestapi + '/backtest', {
  method: 'POST',
  headers: { 'content-type': 'application/json' },
  body: JSON.stringify({
    code: $ref.researchagent.code,
    tickers: $ref.start.tickers,
    offline: false,
    cost_bps: 5,
  }),
})
if (!response.ok) {
  throw new Error('backtest request failed with status ' + response.status)
}
return await response.json()
