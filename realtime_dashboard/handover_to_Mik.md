# FTB Demand vs. Supply app in Snowflake: handover and next steps (For Mik Hartel)

As I wrap up my pro bono project, here's a summary of where things stand. I've rebuilt the FTB Demand vs. Supply dashboard as a **Streamlit app in Snowflake**. It has the same numbers as the Snowflake dashboard, plus things the dashboard can't do: an interactive **county map** (bubble size = lbs distributed, color = food insecurity rate), quick date ranges, and more flexible layouts.

### 1. Links

| Role | Link & Description |
| :--- | :--- |
| **For you (app builder)** | [https://app.snowflake.com/us-east-1/doc90104/#/streamlit-apps/DTDEV.APPS.FTB_DEMAND_SUPPLY](https://app.snowflake.com/us-east-1/doc90104/#/streamlit-apps/DTDEV.APPS.FTB_DEMAND_SUPPLY)<br>*Opens the app inside Snowsight, with access to edit and manage it.* |
| **For viewers** | [https://app.snowflake.com/streamlit/a6484859099771/occ89006/#/apps/atggofmftksiriwfkkbg](https://app.snowflake.com/streamlit/a6484859099771/occ89006/#/apps/atggofmftksiriwfkkbg)<br>*Opens just the app, full screen, with no Snowsight menus. This is the one to send to staff.* |

*The links only work for people who have been granted access (steps below). Sending a link doesn't give access by itself.*

### 2. Where the app lives and who owns it

| Property | Details |
| :--- | :--- |
| **App** | `DTDEV.APPS.FTB_DEMAND_SUPPLY` ("Demand vs. Supply by County") |
| **Location** | Database `DTDEV`, schema `APPS` |
| **Owner role** | `SYSADMIN`. The app runs its queries as this role. |
| **Query warehouse** | `DEV01_TESTING` (X-Small) |
| **Compute pool** | `SYSTEM_COMPUTE_POOL_CPU` (runs the app itself) |
| **Data sources** | `FTB.SILVER.CENSUS_TRACT` (Map the Meal Gap demand, latest year 2023) and the NetSuite tables in `STITCH.SNOWFLAKE_NS_INT` (supply) |

**Your access:** I've given your user (`MIKSNOWFLAKE`) access to open the app, its database and its schema, with the right to share it with others. Your `ACCOUNTADMIN` role also sits above `SYSADMIN`, which owns the app, so you have full control to manage, edit and redeploy it.

**If my account is deleted:** the app keeps working, because it's owned by the `SYSADMIN` role, not my user. The one thing tied to my account is the **source code**, which is in my personal Workspace (folder `ftb-demand-supply-app/`). Before my account is removed, I'll copy it, along with the Snowflake dashboard file `powerbi/ftb_demand_supply.dash` and the guides, to a shared Git repository https://github.com/ltk1877/ftb-pro-bono/tree/cycle3/real-time-dashboard/realtime_dashboard. You'll need it to change or redeploy the app later.

### 3. How to give other people access

Run these in a Snowsight SQL worksheet. In Workspaces SQL files, `USE ROLE` isn't supported, so pick the role in the role selector instead.

**Step 1 – Create a viewer role (one time)**

```sql
USE ROLE USERADMIN;
CREATE ROLE IF NOT EXISTS FTB_APP_VIEWER
  COMMENT = 'Can open the FTB Demand vs. Supply Streamlit app';
GRANT ROLE FTB_APP_VIEWER TO ROLE SYSADMIN;   -- keeps it under the admin hierarchy

USE ROLE SYSADMIN;
GRANT USAGE ON DATABASE  DTDEV                        TO ROLE FTB_APP_VIEWER;
GRANT USAGE ON SCHEMA    DTDEV.APPS                   TO ROLE FTB_APP_VIEWER;
GRANT USAGE ON STREAMLIT DTDEV.APPS.FTB_DEMAND_SUPPLY TO ROLE FTB_APP_VIEWER;
```

*Viewers don't need access to the FTB or STITCH tables, the warehouse or the compute pool. The app runs as its owner (SYSADMIN), so viewers see exactly what the app shows.*

**Step 2 – Add people to the role**

For someone who *already* has a Snowflake user:

```sql
USE ROLE USERADMIN;
GRANT ROLE FTB_APP_VIEWER TO USER <USERNAME>;
```

For someone who needs a *new* user (replace the placeholders; they'll be asked to change the password at first login):

```sql
USE ROLE USERADMIN;
CREATE USER <USERNAME>
  PASSWORD = '<TEMPORARY_PASSWORD>'
  MUST_CHANGE_PASSWORD = TRUE
  EMAIL = '<their.email@example.org>'
  DEFAULT_ROLE = FTB_APP_VIEWER;
GRANT ROLE FTB_APP_VIEWER TO USER <USERNAME>;
```

*Setting `DEFAULT_ROLE = FTB_APP_VIEWER` means the viewer link works right after they sign in, without switching roles. Your account's login and security policies (for example MFA) still apply.*

**Step 3 – Send them the viewer link**

[https://app.snowflake.com/streamlit/a6484859099771/occ89006/#/apps/atggofmftksiriwfkkbg](https://app.snowflake.com/streamlit/a6484859099771/occ89006/#/apps/atggofmftksiriwfkkbg). They sign in with their Snowflake user and the app opens.

**To remove someone later:**

```sql
USE ROLE USERADMIN;
REVOKE ROLE FTB_APP_VIEWER FROM USER <USERNAME>;

-- See who has access to the app
SHOW GRANTS ON STREAMLIT DTDEV.APPS.FTB_DEMAND_SUPPLY;
SHOW GRANTS OF ROLE FTB_APP_VIEWER;
```

### 4. A few things to know

* **Who else can manage it:** any user with the `SYSADMIN` role can open and manage the app. Today that's AHOGAN, CJEANPIERRE, DPACHIMATLA, DVALDEZ, LPILOTO and me.
* **Cost:** users and roles are free. The cost is compute. The app runs one shared instance for all viewers, so adding viewers adds very little; it suspends after 3 days with no viewers. Query results are cached for 1 hour. `DEV01_TESTING` is labeled as a testing warehouse that may be deleted. For the long run, I'd suggest a dedicated X-Small warehouse with a short auto-suspend and a resource monitor (details in the sharing guide).
* **Data freshness:** the NetSuite data comes in through Stitch. The sync paused in late November but is running again (latest load Dec 7, data through Dec 5, 2026). The app's "Days Since Update" card turns red if it goes more than 7 days without new data.
* **Data caveats:** demand is Map the Meal Gap 2023, while supply is the selected recent period. About 1.7% of distributed lbs can't be tied to a county; those show as "Unassigned". Several agency IDs in the distribution data are missing from the NetSuite CUSTOMER table, which is worth checking with whoever manages the Stitch sync.
