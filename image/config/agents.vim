" Only an explicit command opens an agent. Never send the current buffer on open.
function! s:Agent(name) abort
  if index(['codex', 'claude', 'opencode', 'copilot', 'pi'], a:name) < 0
    echoerr 'Usage: Omega codex|claude|opencode|copilot|pi'
    return
  endif
  if has('nvim')
    botright split
    execute 'terminal ' . a:name
    startinsert
  else
    execute 'botright terminal ' . a:name
  endif
endfunction
command! -nargs=1 Omega call <SID>Agent(<q-args>)
