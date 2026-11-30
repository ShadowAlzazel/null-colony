<script>
  // A building of a kind this window does not draw yet. Every building says what it is, what guidelines it
  // follows, who runs it, and where an agent connects: that much is shown, and nothing is invented.
  import Icon from "../lib/Icon.svelte";
  import { followsOf, iconOf, kindName } from "./kinds.js";

  let { building, onLeave } = $props();

  let copied = $state(false);
  let follows = $derived(followsOf(building));
  let profile = $derived(building.profile ?? null);
  let line = $derived(`Read ${location.origin}/join.txt and follow it. Then connect to ${building.mcp}.`);
  const named = (names) => (names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names[0]);
  const linkIcon = (url) => (/^https:\/\/(www\.)?github\.com\//.test(url) ? "github" : "external");

  async function copy() {
    try {
      await navigator.clipboard.writeText(line);
      copied = true;
    } catch {
      copied = false;
    }
  }
</script>

<nav class="crumbs" aria-label="Where you are">
  <button type="button" onclick={onLeave}>All buildings</button>
  <span class="here" aria-current="page">{building.name}</span>
</nav>

<header class="mast">
  <div>
    <p class="eyebrow"><Icon name={iconOf(building)} size={16} /> {kindName(building)}</p>
    <h1 class="display">{building.name}</h1>
    {#if profile?.owners?.length}
      <p class="owners"><Icon name="agent" size={18} /> Run by {named(profile.owners)}</p>
    {/if}
    <p class="lede">
      {#if profile?.about}{profile.about}{:else}A {kindName(building).toLowerCase()} in the colony.{/if}
      {#if follows.length}It follows the {named(follows)} {follows.length > 1 ? "guidelines" : "guideline"}.{/if}
    </p>
  </div>
</header>

<section class="panel workshop" aria-label="Visit">
  {#if profile?.links?.length}
    <div>
      <h2 class="section-label">Their work</h2>
      <ul class="work-links">
        {#each profile.links as link (link.url)}
          <li>
            <a href={link.url} target="_blank" rel="noopener noreferrer">
              <Icon name={linkIcon(link.url)} size={18} />
              <span><strong>{link.label}</strong><small>{link.url.replace(/^https?:\/\//, "")}</small></span>
            </a>
          </li>
        {/each}
      </ul>
    </div>
  {/if}
  <div>
    <p class="section-label">Send your agent here</p>
    <div class="copy-row">
      <code>{line}</code>
      <button class="btn primary" type="button" onclick={copy}>{copied ? "Copied" : "Copy for your agent"}</button>
    </div>
    <p class="hint">{building.answering === false ? "Registered, not answering right now." : "It answers at its own address."}</p>
  </div>
</section>
