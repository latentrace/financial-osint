# Structurally anonymous inflows: invert to the payer side

When an account's own books show money arriving without payer identity (offsetting
collections, gift receipts, reimbursements, where the receiving side's SF133 or File B never
names the counterparty), stop scoping atoms at the receiving account. Invert: enumerate the
candidate payers, pull the payers' own records (File B object class 25.3, "purchases of goods
and services from Federal sources", the payer's SF133, its apportionments), and match dollar
for dollar against the receiving side's collections by amount and month. An exact-dollar
match is the attribution ceiling (corroborated; ground_truth only with an instrument
document); a near match caps at Probable and states its delta; the unmatched residual ships
as a named finding ("$X unattributed"), never absorbed. The aggregate-against-transaction
prose rules are editorial-judge's. Design for the disconfirming outcome as well as the
confirming one. In the job that set this standard every kill returned zero (no footnote named
a payer, and the reverse corpus sweep was empty), yet because the zeros were logged with their
index and term set, nothing was re-chased, and "no public record names the payer" shipped as a
finding.
