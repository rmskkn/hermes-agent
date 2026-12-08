type TerminalName = string | null

export function detectTerminal(env: NodeJS.ProcessEnv = process.env): TerminalName {
  if (env.CURSOR_TRACE_ID) {
    return 'cursor'
  }

  if (env.TERM === 'xterm-ghostty') {
    return 'ghostty'
  }

  if (env.TERM?.includes('kitty')) {
    return 'kitty'
  }

  // Multiplexer/terminal session markers ($TMUX, $STY, ...) are set directly
  // by the process actually hosting this session, so they win over
  // $TERM_PROGRAM: that one is a plain exported env var with no live-session
  // validation, so a value set once (shell rc, a prior VS Code/tmux session)
  // keeps reporting as that terminal forever, in every later shell — even a
  // brand new terminal with its own real $TERM — including after the user
  // has moved on to a terminal (e.g. st) that doesn't implement the
  // sequences the stale value's allowlist entry authorizes.
  if (env.TMUX) {
    return 'tmux'
  }

  if (env.STY) {
    return 'screen'
  }

  if (env.KITTY_WINDOW_ID) {
    return 'kitty'
  }

  if (env.WT_SESSION) {
    return 'windows-terminal'
  }

  if (env.TERM_PROGRAM) {
    // $TERM_PROGRAM is a plain exported env var with no live-session
    // validation — a value set once (shell rc, a stale export surviving
    // from a prior VS Code/tmux session) keeps reporting as that terminal
    // forever, in every later shell, even a brand new one with its own
    // real $TERM and none of the claimed terminal's own session markers
    // (reaching here already means TMUX/STY/KITTY_WINDOW_ID/WT_SESSION are
    // all unset, so a claim naming one of those terminals is necessarily
    // stale). Don't trust it for those — fall through to the real $TERM
    // instead, so we don't send escape sequences only the (absent) claimed
    // terminal understands.
    const claim = env.TERM_PROGRAM
    const requiresOwnMarker = ['tmux', 'screen', 'kitty', 'windows-terminal']

    if (!requiresOwnMarker.includes(claim)) {
      return claim
    }
  }

  return env.TERM ?? null
}

export const env = {
  terminal: detectTerminal()
}

// Terminals known to correctly implement OSC 52 clipboard writes
// (ESC ] 52 ; c ; <b64> BEL/ST — osc() in ink/termio/osc.ts emits BEL
// for most terminals and ST for kitty). When detected, setClipboard() skips the
// native-tool safety net entirely — running wl-copy/xclip/pbcopy in
// parallel with OSC 52 races the terminal's own clipboard write and can
// corrupt it (e.g. wl-copy on Wayland holds the selection in a background
// daemon; stacking two writes within ~30ms triggers a SIGTERM race).
// Intentionally conservative: terminals with known flaky or disabled-by-
// default OSC 52 (iTerm2 disables OSC 52 by default; Alacritty detection
// is unreliable) are not on this list. Users on those terminals keep the
// existing behaviour (native safety net fires alongside OSC 52).
//
// Lives here in utils/env.ts (rather than ink/terminal.ts) so that
// ink/termio/osc.ts can import it without creating a circular dependency:
// ink/terminal.ts already imports `link` from ink/termio/osc.ts.
const OSC52_CAPABLE_TERMINALS = ['ghostty', 'kitty', 'WezTerm', 'windows-terminal', 'vscode']

/** True if this terminal is known to correctly handle OSC 52 clipboard
 *  writes, so setClipboard() can skip the native-tool safety net.
 *  Accepts an optional terminal name for testability; defaults to the
 *  module-level `env.terminal` detected at startup. */
export function supportsOsc52Clipboard(terminal: string | null = env.terminal): boolean {
  return OSC52_CAPABLE_TERMINALS.includes(terminal ?? '')
}
