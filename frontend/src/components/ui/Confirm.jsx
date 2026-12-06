import { create } from 'zustand';
import { Dialog } from './Dialog.jsx';
import { Button } from './Button.jsx';

/** Promise-based confirmation used for destructive or consequential actions. */
const useConfirmStore = create((set) => ({ req: null, set }));

export function confirmAction({ title, body, confirmLabel = 'Confirm', danger = false }) {
  return new Promise((resolve) => {
    useConfirmStore.getState().set({ req: { title, body, confirmLabel, danger, resolve } });
  });
}

export function ConfirmHost() {
  const req = useConfirmStore((s) => s.req);
  const close = (v) => { req?.resolve(v); useConfirmStore.getState().set({ req: null }); };
  return (
    <Dialog
      open={!!req}
      onClose={() => close(false)}
      title={req?.title}
      footer={
        <>
          <Button variant="ghost" onClick={() => close(false)}>Cancel</Button>
          <Button variant={req?.danger ? 'danger' : 'primary'} onClick={() => close(true)} data-autofocus>
            {req?.confirmLabel}
          </Button>
        </>
      }
    >
      <div className="whitespace-pre-line text-sm leading-relaxed text-muted">{req?.body}</div>
    </Dialog>
  );
}
