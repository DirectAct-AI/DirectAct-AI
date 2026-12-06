import { useApp } from '../../store/app.js';
import { sessionsApi } from '../../lib/api.js';
import { sendChat } from '../../lib/socket.js';

/** Continue a remembered task: reuse its conversation when it still exists, otherwise start one. */
export async function resumeTask(task, navigate) {
  const st = useApp.getState();
  let sid = st.sessions.some((s) => s.id === task.session_id) ? task.session_id : null;
  if (!sid) {
    const s = await sessionsApi.create(`Continue: ${task.instruction}`.slice(0, 60));
    st.upsertSession(s);
    sid = s.id;
  }
  st.setActiveSession(sid);
  navigate(`/app/c/${sid}`);
  const content = `Continue: ${task.instruction.slice(0, 200)}`;
  st.addLocalMessage(sid, { id: `local-${Date.now()}`, session_id: sid, role: 'user', content, local: true, created_at: new Date().toISOString() });
  sendChat(sid, content, { resumeTaskId: task.id });
}
