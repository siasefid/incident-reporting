function AppLayout({ children }) {
  return (
    <div className="app-shell">
      <header className="site-header">
        <p className="site-name">Incident reporting guide</p>
        <p className="prototype-label">Research prototype</p>
      </header>
      <main id="main-content" className="main-content">
        {children}
      </main>
      <footer className="site-footer">
        <p>For suspected information security incidents</p>
      </footer>
    </div>
  )
}

export default AppLayout
