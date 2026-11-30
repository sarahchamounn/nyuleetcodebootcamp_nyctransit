// Sign-in. With Firebase configured, users sign in with Google through the Firebase JS SDK
// and every API call carries their ID token. Without it (local dev), a fake "dev:<name>"
// token is used, which the backend accepts only when DEBUG is on.
const cfg = window.APP_CONFIG || {};
const FIREBASE_VERSION = "10.12.2";
const listeners = new Set();
let user = null; // { name, email, uid }
let firebaseAuth = null;

function emit() { listeners.forEach((fn) => fn(user)); }

export function onAuthChange(fn) { listeners.add(fn); fn(user); return () => listeners.delete(fn); }
export function currentUser() { return user; }
export function authMode() { return cfg.firebase ? "firebase" : cfg.devLogin ? "dev" : "none"; }

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = src; s.onload = resolve; s.onerror = () => reject(new Error(`Could not load ${src}`));
    document.head.appendChild(s);
  });
}

export async function initAuth() {
  if (cfg.firebase) {
    const base = `https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}`;
    await loadScript(`${base}/firebase-app-compat.js`);
    await loadScript(`${base}/firebase-auth-compat.js`);
    window.firebase.initializeApp(cfg.firebase);
    firebaseAuth = window.firebase.auth();
    firebaseAuth.onAuthStateChanged((fbUser) => {
      user = fbUser ? { uid: fbUser.uid, email: fbUser.email, name: fbUser.displayName || fbUser.email } : null;
      emit();
    });
  } else if (cfg.devLogin) {
    try {
      const name = localStorage.getItem("devUser");
      if (name) user = { uid: name, name, email: "" };
    } catch { /* ignore */ }
    emit();
  } else {
    emit();
  }
}

export async function signIn() {
  if (firebaseAuth) {
    const provider = new window.firebase.auth.GoogleAuthProvider();
    await firebaseAuth.signInWithPopup(provider);
    return;
  }
  if (cfg.devLogin) {
    const dialog = document.getElementById("dev-login");
    const input = document.getElementById("dev-name");
    input.value = "";
    dialog.showModal();
    dialog.addEventListener("close", function onClose() {
      dialog.removeEventListener("close", onClose);
      const name = input.value.trim().replace(/[^\w.-]/g, "").slice(0, 40);
      if (dialog.returnValue === "ok" && name) {
        try { localStorage.setItem("devUser", name); } catch { /* ignore */ }
        user = { uid: name, name, email: "" };
        emit();
      }
    });
    return;
  }
  throw new Error("auth.unavailable");
}

export async function signOut() {
  if (firebaseAuth) await firebaseAuth.signOut();
  try { localStorage.removeItem("devUser"); } catch { /* ignore */ }
  user = null;
  emit();
}

/** Value for the Authorization header, or null when signed out. */
export async function authHeader() {
  if (!user) return null;
  if (firebaseAuth && firebaseAuth.currentUser) {
    return `Bearer ${await firebaseAuth.currentUser.getIdToken()}`;
  }
  if (cfg.devLogin) return `Bearer dev:${user.uid}`;
  return null;
}
