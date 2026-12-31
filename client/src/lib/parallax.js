// Moves every [data-depth] inside a node as the page scrolls: 0 stays with the page, 1 stays with the
// window, and less than 0 comes forward. Still for anyone who asks for less motion.
// `still` leaves every layer at rest.
// from "top": at rest until the page scrolls. from "middle": at rest when the node is mid-window.
export function parallax(node, { from = "middle", lean = 0, still: fixed = false } = {}) {
  if (fixed) return;
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let frame = 0, pointer = 0;

  function move() {
    frame = 0;
    const layers = node.querySelectorAll("[data-depth]");
    if (still.matches) {
      for (const layer of layers) layer.style.translate = "";
      return;
    }
    const box = node.getBoundingClientRect();
    if (box.bottom < -200 || box.top > innerHeight + 200) return;
    const gone = from === "top" ? Math.max(0, scrollY) : innerHeight / 2 - (box.top + box.height / 2);
    for (const layer of layers) {
      const depth = Number(layer.dataset.depth);
      layer.style.translate = `${(pointer * depth * lean).toFixed(1)}px ${(gone * depth).toFixed(1)}px`;
    }
  }
  const ask = () => (frame ||= requestAnimationFrame(move));
  function point(event) {
    if (event.pointerType !== "mouse") return;
    pointer = 0.5 - event.clientX / innerWidth;
    ask();
  }

  addEventListener("scroll", ask, { passive: true });
  addEventListener("resize", ask);
  still.addEventListener("change", ask);
  if (lean) node.addEventListener("pointermove", point);
  move();
  return {
    destroy() {
      cancelAnimationFrame(frame);
      removeEventListener("scroll", ask);
      removeEventListener("resize", ask);
      still.removeEventListener("change", ask);
      node.removeEventListener("pointermove", point);
    },
  };
}
