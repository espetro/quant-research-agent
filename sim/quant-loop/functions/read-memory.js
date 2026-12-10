const response = await fetch($ref.start.backtestapi + '/memory')
if (!response.ok) {
  throw new Error('memory read failed with status ' + response.status)
}
const payload = await response.json()
return payload.entries || []
