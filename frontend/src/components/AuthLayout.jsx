export default function AuthLayout({ title, subtitle, children }) {
  return (
    <div className="auth-page">
      <section className="auth-hero" aria-hidden="true">
        <div className="brand brand-light">
          <span className="brand-mark">A</span>
          <span className="brand-name">ARTH</span>
        </div>
        <div className="auth-hero-copy">
          <h2>Plan, track and ship — together.</h2>
          <p>Projects, boards and clear ownership, with access rules your whole team can read.</p>
          <ul className="auth-points">
            <li>Drag-and-drop Kanban boards</li>
            <li>Policy-based access control</li>
            <li>Live project statistics</li>
          </ul>
        </div>
        <div className="auth-hero-cards">
          <div className="hero-card"><span className="badge badge-status-todo">Todo</span> Draft launch plan</div>
          <div className="hero-card"><span className="badge badge-status-in_progress">In Progress</span> Build API</div>
          <div className="hero-card"><span className="badge badge-status-completed">Completed</span> Kick-off meeting</div>
        </div>
      </section>
      <section className="auth-panel">
        <div className="auth-card">
          <h1>{title}</h1>
          <p className="muted">{subtitle}</p>
          {children}
        </div>
      </section>
    </div>
  );
}
