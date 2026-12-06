import { memo } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { Check, X, Square, Hand } from 'lucide-react';
import { Pill } from '../../components/ui/Pill.jsx';
import { isActive, stepPhase, taskPhase } from '../../lib/taskModel.js';
import { sendCancelTask } from '../../lib/socket.js';
import { cx, relativeTime } from '../../lib/format.js';

/** Live execution trace for one task — built only from task_state_changed and task_step_* events. */
export const TaskTracker = memo(function TaskTracker({ task, compact = false }) {
  if (!task) return null;
  const phase = taskPhase(task);
  const steps = (task.steps || []).filter(Boolean);
  const active = isActive(task);
  const shown = compact ? steps.slice(-4) : steps;
  return (
    <div className="rounded-[18px] border border-line bg-surface p-4">
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <Pill tone={phase.tone} dot={active}>{phase.label}</Pill>
          <p className="mt-2 line-clamp-3 text-[14px] font-medium leading-snug">{task.instruction || 'Browser task'}</p>
          <p className="mt-1 text-[11.5px] text-faint">
            Started {relativeTime(task.started_at)}{steps.length ? ` · ${steps.length} step${steps.length === 1 ? '' : 's'}` : ''}
          </p>
        </div>
        {active && (
          <button onClick={() => sendCancelTask(task.task_id)} title="Stop this task — Chrome stays open" aria-label="Stop this task"
            className="grid size-9 shrink-0 place-items-center rounded-full border border-line text-muted hover:border-danger/40 hover:text-danger">
            <Square size={12} fill="currentColor" />
          </button>
        )}
      </div>

      {(task.state === 'waiting_for_user' || task.state === 'needs_user_input') && (
        <p className="mt-3 flex items-center gap-2 rounded-ctl bg-amber-soft px-3 py-2 text-[13px] text-amber">
          <Hand size={15} /> Paused — answer the request in the conversation.
        </p>
      )}
      {task.reason && !active && task.state !== 'completed' && (
        <p className="mt-3 rounded-ctl bg-raised px-3 py-2 text-[13px] text-muted">{task.reason}</p>
      )}

      {shown.length > 0 && (
        <ol className="trace mt-4 space-y-3" aria-label="Steps">
          {compact && steps.length > shown.length && (
            <li className="pl-9 text-[12px] text-faint">{steps.length - shown.length} earlier step{steps.length - shown.length === 1 ? '' : 's'}</li>
          )}
          <AnimatePresence initial={false}>
            {shown.map((s) => (
              <motion.li key={s.index} initial={{ opacity: 0, x: -4 }} animate={{ opacity: 1, x: 0 }} className="relative pl-9">
                <span className={cx('absolute left-0 top-0.5 grid size-6 place-items-center rounded-full border-2 bg-surface',
                  s.status === 'done' && 'border-signal text-signal',
                  s.status === 'failed' && 'border-danger text-danger',
                  s.status === 'running' && 'border-ember text-ember')}>
                  {s.status === 'done' && <Check size={12} strokeWidth={3} />}
                  {s.status === 'failed' && <X size={12} strokeWidth={3} />}
                  {s.status === 'running' && <span className="size-2 animate-breathe rounded-full bg-ember" />}
                </span>
                <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-faint">{stepPhase(s.command_type)}</p>
                <p className="break-words text-[13.5px] leading-snug">{s.description || s.output}</p>
                {s.status === 'failed' && s.error && <p className="mt-0.5 text-[12px] text-danger">{s.error}</p>}
                {s.status === 'done' && s.verified === false && <p className="mt-0.5 text-[12px] text-faint">No visible change on the page</p>}
              </motion.li>
            ))}
          </AnimatePresence>
        </ol>
      )}
    </div>
  );
});
