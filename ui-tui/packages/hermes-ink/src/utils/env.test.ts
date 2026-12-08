import { describe, expect, it } from 'vitest'

import { detectTerminal } from './env.js'

describe('detectTerminal', () => {
  it('ignores a stale TERM_PROGRAM=tmux outside an actual tmux session', () => {
    // A real tmux session always sets $TMUX itself. A bare $TERM_PROGRAM=tmux
    // with no $TMUX is a leaked/stale export (shell rc, a prior tmux
    // session) — trusting it sends the Kitty keyboard protocol / xterm
    // modifyOtherKeys to whatever the real terminal actually is (e.g. st),
    // which can't parse them and corrupts the display, most visibly right
    // at a Ctrl+Z suspend/resume redraw.
    expect(detectTerminal({ TERM: 'xterm-256color', TERM_PROGRAM: 'tmux' })).toBe('xterm-256color')
  })

  it('ignores a stale TERM_PROGRAM claiming screen/kitty/windows-terminal without their own marker', () => {
    expect(detectTerminal({ TERM: 'st-256color', TERM_PROGRAM: 'screen' })).toBe('st-256color')
    expect(detectTerminal({ TERM: 'st-256color', TERM_PROGRAM: 'kitty' })).toBe('st-256color')
    expect(detectTerminal({ TERM: 'st-256color', TERM_PROGRAM: 'windows-terminal' })).toBe('st-256color')
  })

  it('trusts TERM_PROGRAM=tmux when $TMUX is actually set', () => {
    expect(detectTerminal({ TERM: 'xterm-256color', TERM_PROGRAM: 'tmux', TMUX: '/tmp/tmux-1/default,1,0' })).toBe(
      'tmux'
    )
  })

  it('still trusts TERM_PROGRAM for terminals with no session marker of their own', () => {
    expect(detectTerminal({ TERM: 'xterm-256color', TERM_PROGRAM: 'vscode' })).toBe('vscode')
    expect(detectTerminal({ TERM: 'xterm-256color', TERM_PROGRAM: 'iTerm.app' })).toBe('iTerm.app')
  })

  it('detects tmux from $TMUX even with no TERM_PROGRAM', () => {
    expect(detectTerminal({ TERM: 'screen-256color', TMUX: '/tmp/tmux-1/default,1,0' })).toBe('tmux')
  })

  it('falls back to bare $TERM with no markers at all', () => {
    expect(detectTerminal({ TERM: 'st-256color' })).toBe('st-256color')
  })
})
