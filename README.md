### Arapl Customization

Custom app for arapl

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch develop
bench install-app arapl_customization
```

### Budget Control: Budget Revision

Increase, reduce or transfer a **submitted** Budget without cancelling it, with an
approval and a full record of every change.

- **Budget Revision** (`BR-.YYYY.-.#####`): type Increase, Reduce or Transfer, a reason,
  and From / To lines. A From line can take at most the line's *available* amount:
  current budget minus what the PO / MR budget check counts as used (submitted POs,
  pending Purchase MRs and non-PO spend). It is checked again at approval.
- **Approval workflow** "Budget Revision Approval": Draft → Pending Review (Budget
  Controller) → Pending Approval (Budget Approver) → Approved, or Rejected back to the
  requester. The requester can never approve their own revision.
- On approval the Budget Account rows change directly. Each row keeps
  `Original Amount`, `Total Increase` and `Total Reduction`; a comment on the Budget
  links to the revision. Cancelling a revision puts the old amounts back.
- **Budget Control Settings**: amount-based approval levels (role per amount range),
  an optional cap on increases (% of original), whether open orders count as used, and
  whether a revised Budget can still be cancelled.
- **Reports**: Budget Revision Register, Revised Budget vs Actual.

Roles added: Budget Requester, Budget Controller, Budget Approver (plus Auditor if
missing). Assign them to users after `bench migrate`.

Tests: `bench --site <site> run-tests --module arapl_customization.tests.test_budget_revision`
(they create their own company and data, and roll back).

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/arapl_customization
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### License

mit
