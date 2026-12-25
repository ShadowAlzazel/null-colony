// Marks a node with the class "seen" the first time it is well inside the window.
export function seen(node) {
  const watch = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    node.classList.add("seen");
    watch.disconnect();
  }, { threshold: 0.4 });
  watch.observe(node);
  return { destroy: () => watch.disconnect() };
}
