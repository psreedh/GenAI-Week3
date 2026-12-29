# CAIE Course Program — n8n Automation Assignments

A collection of **n8n** automation workflows built for the **Social Eagle CAIE Course Program** (`learn. build. operate`).

- **Assignment 8:** [Slack Recipe Bot](#assignment-8-slack-recipe-bot)
- **Assignment 9:** [Google Sheets to Gmail Automation](#assignment-9-google-sheets-to-gmail-automation)

---

## Assignment 8: Slack Recipe Bot

An end-to-end **n8n** automation that works entirely inside **Slack**. A user types the name of a recipe in a Slack channel, an LLM generates a practical bulleted list of products and ingredients with approximate quantities, and the workflow replies directly in the same Slack channel.

### Workflow Overview

```text
Slack Trigger ──▶ Edit Fields (Set) ──▶ Basic LLM Chain ──▶ Code (Format) ──▶ Slack (Send Message)
                                              ▲
                                              │
                                      OpenAI Chat Model
```

### Nodes Used
| Node | Purpose |
| :--- | :--- |
| **Slack Trigger** | Starts the workflow when a user sends a recipe name in Slack. |
| **Edit Fields / Set** | Captures `recipe`, `channel`, and checks `isBot` to ignore bot messages. |
| **Basic LLM Chain** | Calls the connected chat model to generate the ingredient/product list. |
| **OpenAI Chat Model** | Provides the LLM completion (can be swapped for Gemini, Anthropic, or Ollama). |
| **Code Node** | Formats the AI response neatly for Slack (`•` bullets, `*bold*` text) and handles empty/unclear recipe names. |
| **Slack (Send Message)** | Replies with the formatted list in the same Slack channel. |

### Sample Slack Interaction

> **User:** Paneer Butter Masala  
> **Bot:** To make *Paneer Butter Masala* you'll need:  
> • Paneer  
> • Butter  
> • Tomatoes, onions, cashews  
> • Cream, ginger-garlic paste, spices

### Setup & Usage

1. **Import the Workflow**
   - Open n8n and go to **Workflows → Import from File/JSON**.
   - Select the exported Slack Recipe Bot JSON file from this repository.

2. **Connect Credentials (Inside n8n Only)**
   - Link your **Slack** credential on the **Slack Trigger** and **Send a message** nodes.
   - Link your **OpenAI** (or preferred LLM) credential on the **OpenAI Chat Model** node.

3. **Configure the Slack App**
   - Create a Slack app/bot at `api.slack.com` and grant permissions to read and send messages.
   - Enable **Event Subscriptions**, paste your n8n **Production** Request URL (`/webhook/...`, **not** `/webhook-test/...`), and subscribe to bot message events.
   - Turn off **Socket Mode** if you are using the standard n8n **Slack Trigger** webhook node.
   - Install/reinstall the app to your workspace and run `/invite @YourBot` in your test channel.

4. **Activate & Test**
   - Toggle the workflow **Active** in n8n.
   - Post a recipe name (e.g., `Paneer Butter Masala`) in the channel to verify the reply.
   - Test an empty or unclear message to confirm the bot asks the user to try again.

### Troubleshooting

- **`Your URL didn't respond with the value of the challenge parameter`:** Make sure you are using the **Production URL** (`/webhook/...`) with the workflow toggled **Active** (or click **Listen for test event** in n8n if testing `/webhook-test/...`).
- **`Please use https (for security)`:** Re-paste the URL without trailing spaces, click outside the input box to re-trigger validation, and ensure your n8n instance serves a valid HTTPS certificate.
- **Stop / Disable the Bot:** Toggle the workflow **Inactive/Off** in n8n, and optionally disable **Event Subscriptions** in Slack.

### Submission Checklist (Assignment 8)
- [x] Export n8n workflow JSON (without credentials) and push to GitHub
- [x] Include setup and troubleshooting instructions in `README.md`
- [ ] Post working demo video in WhatsApp
- [ ] Post working demo video in the Skool community

---

## Assignment 9: Google Sheets to Gmail Automation

An end-to-end **n8n** workflow that reads rows from a **Google Sheet**, handles empty sheets gracefully, formats the data into a clean email (subject + HTML/plain-text body), and sends it automatically via **Gmail**.

### Workflow Overview

```text
Manual Trigger ──▶ Google Sheets (Get Rows) ──▶ Has Rows? (IF)
                                                   ├── true  ──▶ Format Email (Code) ──▶ Gmail (Send Message)
                                                   └── false ──▶ No Data (Skip)
```

### Nodes Used
| Node | Purpose |
| :--- | :--- |
| **Manual Trigger** | Starts the workflow on demand (can be replaced with a **Schedule Trigger**). |
| **Google Sheets (Get Rows)** | Reads data from the configured sheet. `Always Output Data` is enabled so empty sheets still pass through to the guard. |
| **Has Rows? (IF)** | Checks that at least one row contains data before sending an email. |
| **Format Email (Code)** | Builds a readable `subject`, plain-text `body`, and `htmlBody` using `Name`, `Course`, and `Status` columns. |
| **Gmail (Send Message)** | Sends the structured email to the chosen recipient using your n8n Gmail OAuth credential. |
| **No Data (Skip)** | Safe no-op branch when the sheet is empty (prevents sending blank emails). |

### Sample Email Output

**Subject:** `Data Summary from Google Sheet`

**Body:**
> Hi,
>
> Here is the latest data from the sheet:
>
> - **Name:** Jane Doe | **Course:** CAIE | **Status:** Completed
>
> Regards,  
> Your Automation Bot

### Setup & Usage

1. **Import the Workflow**
   - Open n8n and go to **Workflows → Import from File/JSON**.
   - Select the exported Google Sheets to Gmail workflow JSON file from this repository.

2. **Connect Credentials (Inside n8n Only)**
   - Open the **Google Sheets** node and link your Google Sheets OAuth2 credential.
   - Open the **Gmail** node and link your Gmail OAuth2 credential.
   - Grant the permissions requested by Google.

3. **Configure Your Sheet**
   - Create a Google Sheet with column headers: `name`, `course`, `status` (case-insensitive).
   - In the **Google Sheets** node, set your **Document ID** and **Sheet Name** (e.g., `Sheet1`).

4. **Set the Recipient**
   - Open the **Gmail** node and replace `recipient@example.com` with your target email address.

5. **Test Both Scenarios**
   - **With data:** Add 1+ rows to the sheet and run the workflow. Confirm the formatted email arrives in your inbox.
   - **Empty sheet:** Clear the rows (keep headers) and run again. Confirm the workflow takes the **No Data (Skip)** branch and sends nothing.

### Troubleshooting

#### `Access blocked: Authorization Error` during Google OAuth
- **Test Users:** In Google Cloud Console (**APIs & Services → OAuth consent screen**), if publishing status is **Testing**, add your Gmail address under **Test users**.
- **Redirect URI:** Copy the exact **OAuth Redirect URL** from your n8n credential and add it to **Authorized redirect URIs** in your Google Cloud OAuth 2.0 Client ID.
- **Enable APIs:** Ensure both **Google Sheets API** and **Gmail API** are enabled in **APIs & Services → Library**.

### Submission Checklist (Assignment 9)
- [x] Export n8n workflow JSON (without credentials) and push to GitHub
- [x] Include `README.md` with setup instructions
- [ ] Post working demo video in WhatsApp
- [ ] Post working demo video in the Skool community

---

## Security & Credentials

- All API keys and OAuth credentials are stored strictly inside **n8n**.
- No tokens, client secrets, or API keys are hardcoded in any node or committed to this repository.