// jsdom can't scroll, and says so every time.
if (typeof window !== "undefined") window.scrollTo = () => {};
