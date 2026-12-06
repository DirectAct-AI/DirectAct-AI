export function PageHeader({ icon: Icon, title, subtitle, actions }) {
  return (
    <header className="flex flex-col gap-4 py-6 sm:flex-row sm:items-end sm:justify-between md:py-10">
      <div className="max-w-2xl">
        <div className="flex items-center gap-3">
          {Icon && <span className="grid size-10 place-items-center rounded-[12px] bg-ember-soft text-ember"><Icon size={20} /></span>}
          <h1 className="text-fluid-h1 font-semibold">{title}</h1>
        </div>
        {subtitle && <p className="mt-3 text-[15px] leading-relaxed text-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
    </header>
  );
}
