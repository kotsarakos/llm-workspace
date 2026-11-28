# Email MCP server

Lets llm-workspace's model **prepare** an email: _"Write to george@example.com that I will be 20 minutes late"_. The draft appears as an **editable card inside the chat**. You check it, open it in Gmail or Outlook.com, and **you press Send**.

No account, password or API key. The server has no code that sends, reads or searches email.

## How it works

1. The model calls `draft_email(to, subject, body, cc)`.
2. The server checks the addresses and returns the draft with a card ([MCP Apps](https://modelcontextprotocol.io/specification/draft/extensions/apps)), which Open WebUI shows in the chat.
3. You edit it there. Only when you click **Open in Gmail** (or Outlook.com) does a tab open with the message filled in, and you send it.

Links have a length limit, and Greek letters take six characters each. When the text does not fit (about 1,300 Greek letters), the card says so and you use **Copy text**. Attachments are not supported, and edits in the card are not saved with the chat.

## Contacts (optional)

To say _"write to George"_, create `~/.config/llm-workspace/contacts.txt`:

```
# names, separated by commas = address
George, Giorgos, Γιώργος, Γιώργο = george@example.com
```

Case and accents do not matter. A name must match exactly: an unknown one is never guessed, the model asks you. Addresses from this file go to the card only, not to the model.

## Run

From the repo root, `./start.sh` starts this server. On its own:

```bash
cd mcp-servers/email
uv run email-mcp    # http://127.0.0.1:8771/mcp
```

## Connect it

A fresh install is connected automatically. On an existing install, add it once in **Admin Panel → Settings → Integrations → External Tool Servers → Add Connection**:

| Field     | Value                                      |
| --------- | ------------------------------------------ |
| Type      | click **OpenAPI** so it changes to **MCP** |
| Name / ID | `Email` / `email`                          |
| URL       | `http://host.docker.internal:8771/mcp`     |
| Auth      | **None**                                   |

Then turn on **Email** in the tools menu of a chat.

## Safety and privacy

- **With a cloud model, what you ask and the text it writes are handled by that model's provider.** Use a local model for private emails.
- The card runs in the sandbox of Open WebUI without network access: it cannot load or send anything by itself. It only asks to open a Gmail or Outlook.com link when you click.
- Text from the model is always shown as plain text, and recipients must be valid addresses.
- The server runs no commands and makes no requests. It does not log recipients or text.
- The draft, including addresses, is stored in the chat history of your Open WebUI.
- Opening a draft in a webmail puts its text in the link, so it can stay in your browser history.
- Up to 10 recipients in each field. Listens on `127.0.0.1` only, with DNS-rebinding protection.

## Configuration

| Variable         | Default                                |
| ---------------- | -------------------------------------- |
| `EMAIL_MCP_HOST` | `127.0.0.1`                            |
| `EMAIL_MCP_PORT` | `8771`                                 |
| `EMAIL_CONTACTS` | `~/.config/llm-workspace/contacts.txt` |

## Tests

```bash
uv run pytest
```

Nothing is opened or sent by the tests.
