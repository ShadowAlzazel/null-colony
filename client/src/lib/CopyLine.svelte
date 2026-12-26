<script>
  // One line to copy whole, such as what to tell an agent.
  let { text } = $props();

  let copied = $state(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      copied = true;
    } catch {
      copied = false;
    }
  }
</script>

<div class="copy-row">
  <code>{text}</code>
  <button class="btn" type="button" onclick={copy}>{copied ? "Copied" : "Copy"}</button>
</div>

<style>
  code {
    font-size: 0.9rem;
    border: 1px solid var(--color-line);
    border-radius: 0.25rem;
    background: var(--color-surface);
    overflow-wrap: anywhere;
  }
</style>
