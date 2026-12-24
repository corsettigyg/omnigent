import { defineExtension, type ExtensionContext } from "@omnigent/extension-sdk";
import "./style.css";

interface Learning {
  id: number;
  text: string;
}

interface LearningsList {
  team: string;
  rows: Learning[];
}

async function render(context: ExtensionContext): Promise<void> {
  const root = document.getElementById("root");
  if (!root) throw new Error("Extension root is missing");
  root.replaceChildren();
  const page = document.createElement("main");
  page.className = "page";
  const title = document.createElement("h1");
  const status = document.createElement("output");
  status.setAttribute("aria-live", "polite");
  const list = document.createElement("ul");
  page.append(title, list, status);
  root.append(page);

  try {
    const { team, rows } = await context.server.call<LearningsList>("list");
    title.textContent = `Learnings for ${team}`;
    if (rows.length === 0) status.textContent = "Nothing here yet.";
    for (const row of rows) {
      const item = document.createElement("li");
      const text = document.createElement("span");
      text.textContent = row.text;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "Delete";
      remove.addEventListener("click", () => {
        context.server
          .call("delete", { id: row.id })
          .then(() => render(context))
          .catch((error: unknown) => {
            status.textContent = error instanceof Error ? error.message : "Delete failed";
          });
      });
      item.append(text, remove);
      list.append(item);
    }
  } catch (error: unknown) {
    title.textContent = "Learnings";
    status.textContent = error instanceof Error ? error.message : "Could not load learnings";
  }
}

defineExtension({
  async activate(context) {
    const theme = await context.theme.getCurrent();
    document.documentElement.dataset.theme = theme.theme;
    await context.theme.subscribe((next) => {
      document.documentElement.dataset.theme = next.theme;
    });
    await render(context);
  },
});
