# Proposal B

Priority: be forgiving to customers and callers. Do not raise unless a test requires it, and allow whatever no test forbids.

Not run; I can't execute code here. By reading it against the tests, all 21 should pass.

Required by the tests: apply_code rejects a new code on a paid or cancelled order, and cancel rejects a paid order.

Open points, decided in favour of the caller:
- Repeating a code already on the order returns the order unchanged without raising, even if it is now paid or cancelled.
- Cancelling a cancelled order is allowed and changes nothing.
- Different codes still stack (SAVE10 then HALF), as before.
- New leniency: codes ignore case and surrounding spaces (' half ' is stored as 'HALF').
- New leniency: whole float quantities such as 2.0 are accepted and stored as integers; 1.5 is still rejected.
- Left as is: boolean quantities are still rejected although no test requires it, because True as a quantity is most likely a caller bug. Unknown codes still raise (a test requires it).
