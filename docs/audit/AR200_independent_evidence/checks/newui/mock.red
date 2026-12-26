
> wind-hub-admin@0.3.0 test:e2e:mock
> NODE_PATH=node_modules playwright test --config playwright.mock.config.ts

[WebServer]
[WebServer] > wind-hub-admin@0.3.0 dev:mock
[WebServer] > vite --mode mock --host 127.0.0.1 --port 15174 --strictPort
[WebServer]
[WebServer] (node:3328621) Warning: The 'NO_COLOR' env is ignored due to the 'FORCE_COLOR' env being set.
[WebServer] (Use `node --trace-warnings ...` to show where the warning was created)
[WebServer] 3:39:19 PM [vite] (client) Re-optimizing dependencies because vite config has changed
[WebServer]
[WebServer]   VITE v7.3.6   mock   ready in 140 ms
[WebServer]
[WebServer]   ➜  Local:   http://127.0.0.1:15174/

Running 1 test using 1 worker

(node:3328665) Warning: The 'NO_COLOR' env is ignored due to the 'FORCE_COLOR' env being set.
(Use `node --trace-warnings ...` to show where the warning was created)
  ✘  1 ../../tests/e2e/web/mock.spec.ts:3:5 › demo navigation (21.4s)


  1) ../../tests/e2e/web/mock.spec.ts:3:5 › demo navigation ────────────────────────────────────────

    Error: expect(locator).toBeVisible() failed

    Locator: getByText(/独立演示数据/).first()
    Expected: visible
    Timeout: 20000ms
    Error: element(s) not found

    Call log:
      - Expect "toBeVisible" getByText(/独立演示数据/).first() with timeout 20000ms
      - waiting for getByText(/独立演示数据/).first()


      4 |   test.setTimeout(120000)
      5 |   await page.goto('/')
    > 6 |   await expect(page.getByText(/独立演示数据/).first()).toBeVisible({ timeout: 20000 })
        |                                                  ^
      7 |   await tour(page)
      8 | })
      9 |
        at /home/luo/wind-hub/tests/e2e/web/mock.spec.ts:6:50

    Error Context: test-results/mock-demo-navigation/error-context.md

  1 failed
    ../../tests/e2e/web/mock.spec.ts:3:5 › demo navigation ─────────────────────────────────────────
