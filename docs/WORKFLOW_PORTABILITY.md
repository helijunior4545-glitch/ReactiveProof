# Workflow portability (V6.6)

Export a validated plan from Build, then choose Import plan in Session drafts. Files up to 32 KiB using reactiveproof.workflow.v1 are accepted. The server validates the six string parameters and reconstructs the plan; imported preview, deployment and live metadata are never trusted. Import restores an unsaved editable draft, does not overwrite saved drafts and sends no blockchain transactions. Run preview again before exporting or preparing deployment. Save draft creates a separate session draft. No private keys belong in workflow files.
