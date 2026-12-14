# Patient and coach inbox

[Open the synthetic preview](http://127.0.0.1:6006/?path=/story/people--inbox) or [run the connected app](../README.md#run-locally). The preview demonstrates the layout only. This demo has no monitored hours or promised response time. Use synthetic messages only.

## Try a conversation

1. Upgrade to revision 0008 and reapply the [runtime grants](tenancy.md). Start the web app and API with the same clinic selected.
2. Use separate patient and coach browser profiles. [Accept a coaching request](coaching.md). Open **Account > Inbox** in both profiles.
3. Select the contact and send a short note. Pending means the request is in flight. Sent means the database committed the message. It does not confirm that the recipient read it.
4. Simulate an offline send. Reconnect and choose Retry without changing the draft. The same key is reused while the conversation stays mounted. Editing, switching threads or reloading starts a new draft.
5. End the assignment. Both participants lose server access. On the next rejected read or send, the screen clears the conversation. An offline browser cannot detect a revocation until it reconnects.

## Delivery and privacy

All routes use the clinic prefix under /api/v1/clinics/{clinic_id}. The assignment UUID identifies the thread. GET /inbox lists active contacts. GET /threads/{key}/messages?after=0 reads up to 50 messages in ascending position order. Continue with the last position. GET /inbox/events sends a content-free SSE refresh pulse and closes, asking the browser to reconnect after 15 seconds. This is periodic refresh, so updates can be delayed.

POST /threads/{key}/messages takes a CSRF token, a UUID Idempotency-Key header and a JSON body like `{"body":"Can we review my goals on Friday?"}`. The server locks the assignment before allocating a position. Message, audit and outbox writes commit together. Reusing a key with different text returns 409. The audit and event carry no message text. The UI keeps drafts in memory.

Stop the app before testing rollback on a disposable database. Downgrading to 0007 deletes message history and retry keys. Upgrade again and reapply grants before starting the API.
