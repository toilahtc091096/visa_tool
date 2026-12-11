# n8n workflow diagram (active workflows only)

Built from the exports in `n8n-flow/workflows/` (workflows with `active: true`), 2026-12-09.
Disabled workflows are left out: the old manual WF-01 entries (hai/phong/tai), WF-15 Rerun Prepare, WF01-GENERAL-SCAN, Classify Hoso, the old Crop Image, the old WF-04D (Vuic2…), WF-04G copy, and the old WF-COMMON Merge N Images To PDF.

Open the Markdown preview in VS Code (Ctrl+Shift+V) to see the diagram. For Mermaid it needs the "Markdown Preview Mermaid Support" extension; GitHub renders it out of the box.

## 1. Main flow: one visa case (China COVA)

```mermaid
flowchart TD
    %% ===== Entry =====
    STAFF(["👤 Staff<br/>/web tab Khai hồ sơ"]) -->|Gửi| SRV_START["server.py<br/>/web/start"]
    SRV_START -->|"webhook visa-start<br/>X-Api-Key"| WF00["WF-00 Web Start"]
    WF00 --> WF01["WF01-GENERAL<br/>download folder from R2"]
    WF01 --> WF02["WF-02 PDF & Image Preprocessing<br/>PDF → images (/convert-input-pdfs)"]
    WF02 --> WF03["WF-03 Binary Loader<br/>load images (/r2/folders/download)"]
    WF03 --> WF04{"WF-04 Document Classification<br/>OpenAI classifies each file<br/>+ Redis folder context"}

    %% ===== Group-specific processors =====
    WF04 -->|general_document| WF05["WF-05 General Document Router"]
    WF04 -->|family| WF04B["WF-04B Family Processor"]
    WF04B --> WF04C["WF-04C Family Extractor"]
    WF04 -->|special docs<br/>qdct, invitation letter...| WF04D["WF-04D Special Documents Processor"]
    WF04 -->|Du Hoc| WF04DS["WF-04D School Processor<br/>EDU QDDH (Google Vision)"]
    WF04 -->|minor| WF04E["WF-04E Under 18 Processor"]
    WF04 -->|companion| WF04F["WF-04F Companion Processor"]
    WF04 -->|work| WF04G["WF-04G Work Processor"]
    WF04 -->|education| WF04H["WF-04H Edu Processor"]
    WF04 -->|visit| WF04I["WF-04I Visit Relatives Processor"]
    WF04 -->|info| WFINFO["WF- Extracted INFO<br/>(/r2/images/get)"]

    %% ===== Per-document dispatch =====
    WF05 --> WF05B{"WF-05B Processor Dispatcher"}
    WF05B -->|passport| WF06["WF-06 Passport Processor"]
    WF05B -->|residence| WF07["WF-07 Residence Processor"]
    WF07 --> WF07B["WF-07B Residence PDF Builder<br/>(/upload-html-to-pdf)"]
    WF05B -->|portrait| WF08["WF-08 Portrait Processor"]
    WF05B -->|china_visa| WF09["WF-09 China Visa Processor"]
    WF05B -->|foreign_visa| WF10["WF-10 Foreign Visa Processor"]
    WF05B -->|blank_passport| WF11["WF-11 Blank Passport Processor"]

    %% ===== Building the payload & output =====
    WF04 -->|after all processors finish| WF12["WF-12 Payload Builder<br/>build curl / payload"]
    WF12 --> WF13["WF-13 Submission<br/>override visa type, validate passportNumber"]
    WF13 -->|"/web/progress step=done + curl"| SRV_PROG["server.py /web/progress"]
    SRV_PROG --> STAFF2(["👤 Staff checks the curl<br/>→ popup 'Chạy /run?'"])
    STAFF2 -->|/run| COVA[("COVA<br/>visaforchina")]
    WF13 --> WF14["WF14 Clear File<br/>(/r2/folders/archive)"]

    %% ===== Notifications =====
    WF13 --> WF20
    WF01 --> WF20
    WF06 --> WF20
    WF07B --> WF20
    WF08 --> WF20
    WF09 --> WF20
    WF20["WF-20 Notification Service<br/>Route To Groups"] --> TG[("Telegram<br/>per staff / house group")]

    classDef entry fill:#e3f2fd,stroke:#1565c0
    classDef proc fill:#fff8e1,stroke:#f9a825
    classDef out fill:#e8f5e9,stroke:#2e7d32
    classDef ext fill:#eeeeee,stroke:#616161
    class STAFF,STAFF2,SRV_START,SRV_PROG,WF00,WF01 entry
    class WF04B,WF04C,WF04D,WF04DS,WF04E,WF04F,WF04G,WF04H,WF04I,WFINFO,WF06,WF07,WF07B,WF08,WF09,WF10,WF11 proc
    class WF12,WF13,WF14,WF20 out
    class COVA,TG ext
```

## 2. Shared helper workflows (called by many others)

```mermaid
flowchart LR
    WF06["WF-06 Passport"] --> CROP["Crop Image<br/>(OpenAI finds the crop box)"]
    WF09["WF-09 China Visa"] --> CROP
    WF10["WF-10 Foreign Visa"] --> CROP
    WF11["WF-11 Blank Passport"] --> CROP

    WF04D["WF-04D Special Docs"] --> MERGE["WF-COMMON Merge N Images To PDF<br/>- Downsized (/upload-html-to-pdf)"]
    WF04DS["WF-04D School EDU QDDH"] --> MERGE
    WF04D --> DIV["WF-COMMON Resolve China Division<br/>China address → division code"]
    WF04DS --> DIV
    WF04I["WF-04I Visit Relatives"] --> DIV

    MERGE --> GFN["Get Folder Name<br/>(Redis passport_extracted_info)"]
    WF04E["WF-04E Under 18"] --> GFN
    WF04I --> GFN
```

## 3. Monitoring & errors

```mermaid
flowchart LR
    ERR(["Any workflow errors"]) --> EH["WF Error Handler<br/>(errorTrigger)"] --> WF20["WF-20 Notification Service"] --> TG[("Telegram")]
    CRON(["Schedule 7h / 13h / 19h"]) --> WF16["WF-16 Health Check"] -->|"GET /health"| HOUSES["server.py<br/>HAI :10000 · PHONG :20000 · TAI :30000"]
    WF16 -->|server down| TG
```

## 4. Zalo case intake & case status (separate cluster)

```mermaid
flowchart TD
    ZALO(["Zalo / Google Sheet"]) -->|"webhook zalo-ho-so"| ZA["Zalo - Phân loại hồ sơ Bắc/Nam<br/>+ duyệt Telegram - tích hợp WF Log"]
    ZA -->|OpenAI| ZA_AI["Sort the case: North / South"]
    ZA -->|Drive API| GD[("Google Drive")]
    ZA -->|approval message| TG[("Telegram")]
    TG -->|"webhook zalo-duyet"| ZA
    ZALO -->|"webhook zalo-sheet"| ZA
    ZA -->|"hoso-state-register / hoso-state-read"| ZB["Zalo HS - Trạng thái và DecisionLogs"]

    ZB -->|"webhook tg-bot (Telegram commands)"| TG
    ZB -->|"hoso-visa-check / schedule"| COVA[("COVA online/list<br/>check status")]
    ZB -->|"hoso-token-info · hoso-tg-bots · hoso-zalo-sent"| ZB
    ZB --> GD
```

## 5. Active workflow list

| Group | Workflow | ID | Trigger | Role |
|---|---|---|---|---|
| Entry | WF-00 Web Start | l0eRTfKdjgM8fxIY | webhook `visa-start` | Receives the job from /web/start (checks X-Api-Key) |
| Entry | WF01-GENERAL | C7zccdpfM4nLJmlf | sub-workflow | Downloads the folder from R2, reports progress |
| Pipeline | WF-02 PDF & Image Preprocessing | Bt8AQrVkd2IKp3yi | sub-workflow | Converts PDF → images |
| Pipeline | WF-03 Binary Loader | POmuZ1SnTvlLhKpM | sub-workflow | Loads the images |
| Pipeline | WF-04 Document Classification | XTidaz4TcoAia1Ts | sub-workflow | AI classifies documents, splits into groups |
| Group | WF-04B Family Processor → WF-04C Family Extractor | 4t83OZPkXOvAlMCo / ZQ9W66UJELHrlmFs | sub-workflow | Family members |
| Group | WF-04D Special Documents Processor | a0y4E80S1K4C6G2C | sub-workflow | qdct, invitation letter, special documents |
| Group | WF-04D School Processor - EDU QDDH | zgLbsWp4suTyj8Je | sub-workflow | Study abroad (Google Vision) |
| Group | WF-04E Under 18 Processor | fFsXlOd0OtbhxhJM | sub-workflow | Minors |
| Group | WF-04F Companion Processor | VcrPlOGoBoRW4fdC | sub-workflow | Companion |
| Group | WF-04G Work Processor | jWF3sHSXuEiHnl9D | sub-workflow | Work |
| Group | WF-04H Edu Processor | zpn0b1KPRYaZgj0S | sub-workflow | Education |
| Group | WF-04I Visit Relatives Processor | OF4tiRSogscqGIbi | sub-workflow | Visiting relatives |
| Group | WF- Extracted INFO | dx8GBdy53PZ1NnyP | sub-workflow | Reads the info file |
| Documents | WF-05 General Document Router → WF-05B Processor Dispatcher | eM053AYTrUeLuzA3 / F89RK0bOMHJmTV5L | sub-workflow | Dispatches each document type |
| Documents | WF-06 Passport Processor | f11sck2DRHkfvgC4 | sub-workflow | Passport |
| Documents | WF-07 Residence → WF-07B Residence PDF Builder | eI1YA38wzABK7YuU / kfG0wbFqgu1l69d2 | sub-workflow | Residence (CT07) |
| Documents | WF-08 Portrait Processor | Aridvz5RwDbpEiFR | sub-workflow | Portrait photo |
| Documents | WF-09 China Visa Processor | lY6VcyI3JRIs637I | sub-workflow | Old China visa / residence permit |
| Documents | WF-10 Foreign Visa Processor | kqwZxNDonOh0ag4Z | sub-workflow | Foreign visas |
| Documents | WF-11 Blank Passport Processor | WsuEAHyY88thLoaj | sub-workflow | Blank passport pages |
| Output | WF-12 Payload Builder | TUjo0UNpWDiDQ541 | sub-workflow | Builds the payload |
| Output | WF-13 Submission | h1RDOQmZvv0Bac1j | sub-workflow | Sends the curl to /web/progress |
| Output | WF14 Clear File | gnqcu6RCLLvFanYw | sub-workflow | Archives the folder on R2 |
| Shared | Crop Image | oJ0ZtlxEimI6r7dn | sub-workflow | Crops images |
| Shared | Get Folder Name | 7WNUsheS0xBb00Aq | sub-workflow | Reads the folder from Redis |
| Shared | WF-COMMON Merge N Images To PDF - Downsized | KhwcRsV8AZ56vYg0 | sub-workflow | Merges images into a PDF |
| Shared | WF-COMMON Resolve China Division | BTd8dN5tfmJrcGRS | sub-workflow | China division code |
| Notification | WF-20 Notification Service | V7kay5BbH88xyMf2 | sub-workflow | Sends Telegram messages |
| Monitoring | WF Error Handler | avi5mDIDPYaIk0k7 | errorTrigger | Error alerts |
| Monitoring | WF-16 Health Check | 2hqLNbula4AbZXuT | schedule 7h/13h/19h | Checks /health on the 3 houses |
| Zalo | Zalo - Phân loại hồ sơ Bắc/Nam + duyệt Telegram | yAnFDjPYiJ5u0GKx | webhooks + schedule | Case intake from Zalo |
| Zalo | Zalo HS - Trạng thái và DecisionLogs | q6kkEUQWGmQ5sdnp | webhooks + schedule | Case status, Telegram bot, COVA check |

Note: `n8n-flow/workflows/` has 2 exports of each workflow (`Name (id).json` and `Name_id.json`), both counted once above.
