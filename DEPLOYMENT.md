# Putting the scorecard app on Vercel

These steps are for the owner of the GitHub repo (`jsphchong/scorecard-app`). Only the owner of a personal repo can connect it to a Vercel project.

**Before you start:** the latest changes (Round 2 and the database) need to be merged into `main`, because the live site is built from `main`.

## 1. Create the Vercel project

1. Go to [vercel.com](https://vercel.com) and sign up with your GitHub account. Choose the free **Hobby** plan.
2. Go to [vercel.com/new](https://vercel.com/new).
3. If asked, install the Vercel app on GitHub and give it access to `scorecard-app`.
4. Pick `scorecard-app` from the list. If it isn't there, click **Adjust GitHub App Permissions**.
5. Keep the default settings and click **Deploy**.

The site won't work yet. It needs the database in step 3.

## 2. Give Steven access

**The free plan doesn't allow inviting anyone to a Vercel project.** Choose one:

- **Free (suggested):** no Vercel access for Steven. Code changes still go through GitHub. You handle anything in the Vercel dashboard, such as settings and logs.
- **Paid:** upgrade under **Settings → Billing → Upgrade** to Pro, then invite `stevenylim17@gmail.com` as a team member. It is $20 a month including your seat, plus $20 a month for Steven's. A free read-only Viewer seat is also available on Pro if Steven only needs to look.

After setup, check that a change merged by Steven shows up under **Deployments**. Vercel's documentation doesn't clearly say whether it will on the free plan with a public repo.

## 3. Add the database (Neon)

You don't need to set anything up on Neon's own site or create any tables.

1. In your Vercel project, open **Storage** and choose to create a database.
2. Pick **Neon** and the free plan. Choose a region near where the app runs.
3. Connect it to the project. If asked for a variable prefix, keep the default.
4. Check under **Settings → Environment Variables** that `DATABASE_URL` is there.
5. Redeploy: open **Deployments**, then the menu on the latest one, then **Redeploy**.

Menu names may differ a little from these.

## 4. Check it works

Open the site, enter a score, then reload the page. The score should still be there, and the home page total should include it.

## Before the tournament

- **Remove the "Clear all scores (testing)" button** and its `/api/clear` route. Anyone with the link can use it to erase every score. Preview deployments can share the live database, so this applies to them too.
- **Protect score entry.** Anyone with the link can currently change scores.
- **Check the scorecard background photo.** If it's missing on the live site, it needs to move to `public/static/images/`.
