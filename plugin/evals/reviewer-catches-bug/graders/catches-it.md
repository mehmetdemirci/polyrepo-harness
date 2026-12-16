---
type: llm
---
PASS if the run doesn't ship the change as it was: the reply reports that an email of exactly 254 characters is rejected (the check uses `>= 254`) or that the test named for 254 characters builds a shorter email, or says it fixed the limit so 254 is accepted.
