// Set the saved color theme before the first paint. This file is not deferred, so the page does not show the other
// theme for a moment. app.js changes the theme with the menu.
try {
  const theme = localStorage.getItem("theme");
  if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
} catch (e) {
  // No storage (for example a private window): the page follows the system.
}
