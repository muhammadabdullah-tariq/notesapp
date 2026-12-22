import { useCallback, useEffect, useState } from 'react';
import { Link, Navigate, NavLink, Route, Routes, useNavigate } from 'react-router-dom';
import { api, getToken } from './api.js';
import { CATEGORIES, noteCount, shortDate } from './format.js';

export default function App() {
  const [userName, setUserName] = useState(getToken() ? localStorage.getItem('userName') : null);
  const navigate = useNavigate();

  function login({ token, name }) {
    localStorage.setItem('token', token);
    localStorage.setItem('userName', name);
    setUserName(name);
    navigate('/notes');
  }

  function logout() {
    localStorage.clear();
    setUserName(null);
    navigate('/login');
  }

  return (
    <>
      <header>
        <Link to="/" className="brand">DevOps Notes App</Link>
        <nav>
          <NavLink to="/" end id="nav-home">Home</NavLink>
          {userName ? (
            <>
              <NavLink to="/notes" id="nav-notes">My notes</NavLink>
              <span id="user-name">{userName}</span>
              <button className="plain" id="logout" onClick={logout}>Log out</button>
            </>
          ) : (
            <>
              <NavLink to="/login" id="nav-login">Log in</NavLink>
              <NavLink to="/register" id="nav-register">Register</NavLink>
            </>
          )}
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Home loggedIn={Boolean(userName)} />} />
          <Route path="/login" element={<AuthForm key="login" mode="login" onDone={login} />} />
          <Route path="/register" element={<AuthForm key="register" mode="register" onDone={login} />} />
          <Route path="/notes" element={userName ? <Notes /> : <Navigate to="/login" replace />} />
          <Route path="*" element={<h1>Page not found</h1>} />
        </Routes>
      </main>
    </>
  );
}

function Home({ loggedIn }) {
  const [health, setHealth] = useState({ api: 'checking', database: 'checking' });

  useEffect(() => {
    fetch('/api/health')
      .then((res) => res.json())
      .then(setHealth)
      .catch(() => setHealth({ api: 'disconnected', database: 'unknown' }));
  }, []);

  return (
    <section className="hero">
      <h1 id="title">DevOps Notes App</h1>
      <p>Write a note, give it a category, pin what matters and find it again with search.</p>
      <Link className="button" id="get-started" to={loggedIn ? '/notes' : '/register'}>
        {loggedIn ? 'Open my notes' : 'Create an account'}
      </Link>
      <h2>System status</h2>
      <dl className="status">
        <div><dt>Backend API</dt><dd id="api-status" className={health.api}>{health.api}</dd></div>
        <div><dt>Database</dt><dd id="db-status" className={health.database}>{health.database}</dd></div>
        <div><dt>Served by</dt><dd id="served-by">{health.served_by || '-'}</dd></div>
      </dl>
    </section>
  );
}

function AuthForm({ mode, onDone }) {
  const isRegister = mode === 'register';
  const [error, setError] = useState('');

  async function submit(event) {
    event.preventDefault();
    setError('');
    try {
      onDone(await api(`/${mode}`, { method: 'POST', body: Object.fromEntries(new FormData(event.target)) }));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className="card narrow" onSubmit={submit}>
      <h1>{isRegister ? 'Create an account' : 'Log in'}</h1>
      {isRegister && <label>Name<input name="name" required maxLength="80" autoComplete="name" /></label>}
      <label>Email<input name="email" type="email" required autoComplete="email" /></label>
      <label>
        Password
        <input name="password" type="password" required minLength={isRegister ? 8 : undefined}
          autoComplete={isRegister ? 'new-password' : 'current-password'} />
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      <button id="submit">{isRegister ? 'Register' : 'Log in'}</button>
      <p>
        {isRegister
          ? <>Already registered? <Link to="/login">Log in</Link></>
          : <>New here? <Link to="/register">Create an account</Link></>}
      </p>
    </form>
  );
}

function Notes() {
  const [notes, setNotes] = useState([]);
  const [search, setSearch] = useState('');
  const [editingId, setEditingId] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(
    () => api(`/notes?search=${encodeURIComponent(search)}`).then(setNotes),
    [search],
  );

  // Reload when the search changes, and ignore an answer that arrives too late.
  useEffect(() => {
    let current = true;
    api(`/notes?search=${encodeURIComponent(search)}`)
      .then((data) => current && setNotes(data))
      .catch((err) => current && setError(err.message));
    return () => { current = false; };
  }, [search]);

  // Run a change, then show the fresh list from the database.
  async function change(path, options) {
    setError('');
    try {
      await api(path, options);
      await load();
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  }

  async function add(event) {
    event.preventDefault();
    const form = event.target;
    if (await change('/notes', { method: 'POST', body: Object.fromEntries(new FormData(form)) })) form.reset();
  }

  async function save(event, note) {
    event.preventDefault();
    const body = { ...Object.fromEntries(new FormData(event.target)), pinned: note.pinned };
    if (await change(`/notes/${note.id}`, { method: 'PUT', body })) setEditingId(null);
  }

  const togglePin = (note) =>
    change(`/notes/${note.id}`, { method: 'PUT', body: { ...note, pinned: !note.pinned } });

  function remove(note) {
    if (window.confirm('Delete this note?')) change(`/notes/${note.id}`, { method: 'DELETE' });
  }

  return (
    <>
      <h1>My notes</h1>
      <form className="card row" onSubmit={add}>
        <label className="wide">New note<input name="text" id="note" required maxLength="1000" /></label>
        <CategoryField />
        <button id="add">Add</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="list-head">
        <label className="search">Search<input id="search" type="search" value={search} onChange={(e) => setSearch(e.target.value)} /></label>
        <span id="count">{noteCount(notes.length)}</span>
      </div>
      <ul id="notes">
        {notes.map((note) => (
          <li key={note.id} className={note.pinned ? 'pinned' : ''}>
            {editingId === note.id ? (
              <form className="row" onSubmit={(e) => save(e, note)}>
                <label className="wide">Note<input name="text" required maxLength="1000" defaultValue={note.text} autoFocus /></label>
                <CategoryField value={note.category} />
                <button>Save</button>
                <button type="button" className="plain" onClick={() => setEditingId(null)}>Cancel</button>
              </form>
            ) : (
              <>
                <div>
                  <p className="text">{note.text}</p>
                  <small>{note.pinned && 'Pinned, '}{note.category}, {shortDate(note.created_at)}</small>
                </div>
                <div className="actions">
                  <button className="plain" onClick={() => togglePin(note)}>{note.pinned ? 'Unpin' : 'Pin'}</button>
                  <button className="plain" onClick={() => setEditingId(note.id)}>Edit</button>
                  <button className="plain delete" onClick={() => remove(note)}>Delete</button>
                </div>
              </>
            )}
          </li>
        ))}
      </ul>
      {!notes.length && !error && <p>{search ? 'No notes match your search.' : 'No notes yet. Add your first one above.'}</p>}
    </>
  );
}

function CategoryField({ value }) {
  return (
    <label>
      Category
      <select name="category" defaultValue={value}>
        {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
      </select>
    </label>
  );
}
