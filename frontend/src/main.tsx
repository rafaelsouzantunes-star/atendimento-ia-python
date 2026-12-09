import React from "react";
import ReactDOM from "react-dom/client";
// Base tokens first: App.css redefines them for dark mode and must load after.
import "./index.css";
import App from "./App";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
