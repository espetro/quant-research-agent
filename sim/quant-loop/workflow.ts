// @sim-sdk 1
import {
  agent,
  codeFile,
  fn,
  js,
  loop,
  response,
  setVariables,
  t,
  trigger,
  workflow,
} from '@sim/workflow-sdk'

export default workflow(
  'Self-improving quant research',
  {
    description: 'Research → sandboxed backtest → critic → reviewer → revision/memory loop.',
    variables: {
      feedback: { type: 'string', value: '' },
      approved: { type: 'boolean', value: false },
      revision: { type: 'number', value: 0 },
    },
  },
  ({ vars }) => {
    const start = trigger.start('Start', {
      inputFormat: {
        goal: 'string',
        tickers: 'array',
        rounds: 'number',
        backtestapi: 'string',
      },
    })

    const rounds = loop.for('Research rounds', { count: 5 }, (round) => {
      const reset = setVariables('Reset round state', {
        variables: [
          { variableId: vars.feedback, value: '' },
          { variableId: vars.approved, value: false },
          { variableId: vars.revision, value: 0 },
        ],
      })
      const readMemory = fn('Read memory', { code: codeFile('./functions/read-memory.js') })

      const revisions = loop.doWhile(
        'Revision loop',
        { condition: js`${vars.approved} === false && ${vars.revision} < 3` },
        (revision) => {
          const research = agent('Research Agent', {
            model: 'claude-haiku-4-5',
            messages: [
              {
                role: 'system',
                content:
                  'You are a disciplined quant researcher. Return only structured output. The code must define signal(df), where df is a date-indexed adjusted-close price DataFrame with tickers as columns, and return a same-shaped pandas DataFrame of positions in [-1, 1]. Never use future data, network access, file access, or imports beyond pandas/numpy. The backtester already shifts positions by one day.',
              },
              {
                role: 'user',
                content: t`Goal: ${start.goal}
Universe: ${start.tickers}
Round: ${round.index}
Revision: ${vars.revision}
Lessons memory: ${readMemory.result}
Feedback to fix: ${vars.feedback}`,
              },
            ],
            responseFormat: {
              name: 'strategy_candidate',
              strict: true,
              schema: {
                type: 'object',
                additionalProperties: false,
                required: ['hypothesis', 'code'],
                properties: {
                  hypothesis: { type: 'string' },
                  code: { type: 'string' },
                },
              },
            },
          })

          const backtest = fn('Run Backtest', { code: codeFile('./functions/run-backtest.js') })
          const papertrade = fn('Run Paper Trade', {
            code: codeFile('./functions/run-papertrade.js'),
          })

          const critic = agent('Self Critic', {
            model: 'claude-haiku-4-5',
            messages: [
              {
                role: 'system',
                content:
                  'Audit generated quant strategy code for lookahead bias, leakage, unsafe execution, invalid output contracts, fragile parameters and overfitting. Be strict and concrete.',
              },
              {
                role: 'user',
                content: t`Code:\n${research.code}\n\nBacktest metrics:\n${backtest.result}\n\nPaper execution metrics:\n${papertrade.result}\n\nReturn critical/warnings/notes.`,
              },
            ],
            responseFormat: {
              name: 'critic_audit',
              strict: true,
              schema: {
                type: 'object',
                additionalProperties: false,
                required: ['critical', 'warnings', 'notes'],
                properties: {
                  critical: { type: 'array', items: { type: 'string' } },
                  warnings: { type: 'array', items: { type: 'string' } },
                  notes: { type: 'array', items: { type: 'string' } },
                },
              },
            },
          })

          const reviewer = agent('Reviewer Agent', {
            model: 'claude-haiku-4-5',
            messages: [
              {
                role: 'system',
                content:
                  'You are a strict portfolio manager. Approve only when there are no critical findings, OOS Sharpe exceeds 0.8, OOS max drawdown is above -20%, and OOS Sharpe retains at least half of positive train Sharpe. Otherwise reject with concise actionable feedback and one lesson.',
              },
              {
                role: 'user',
                content: t`Hypothesis: ${research.hypothesis}
Code:\n${research.code}
Backtest result: ${backtest.result}
Paper execution result: ${papertrade.result}
Critic audit: critical=${critic.critical}; warnings=${critic.warnings}`,
              },
            ],
            responseFormat: {
              name: 'pm_review',
              strict: true,
              schema: {
                type: 'object',
                additionalProperties: false,
                required: ['approved', 'feedback', 'lesson'],
                properties: {
                  approved: { type: 'boolean' },
                  feedback: { type: 'string' },
                  lesson: { type: 'string' },
                },
              },
            },
          })

          const nextState = fn('Next revision state', {
            code: codeFile('./functions/next-state.js'),
          })
          const updateState = setVariables('Update revision state', {
            variables: [
              { variableId: vars.feedback, value: nextState.result.feedback },
              { variableId: vars.approved, value: nextState.result.approved },
              { variableId: vars.revision, value: nextState.result.revision },
            ],
          })
          const writeMemory = fn('Write memory', { code: codeFile('./functions/write-memory.js') })

          revision.to(research)
          research.to(backtest)
          backtest.to(papertrade)
          papertrade.to(critic)
          critic.to(reviewer)
          reviewer.to(nextState)
          nextState.to(updateState)
          updateState.to(writeMemory)
        }
      )

      round.to(reset)
      reset.to(readMemory)
      readMemory.to(revisions)
    })

    const done = response('Done', {
      body: { ok: true, rounds: rounds.results },
    })

    start.to(rounds)
    rounds.to(done)
  }
)
