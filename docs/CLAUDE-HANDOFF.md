# Optional animation handoff for Claude

The user may build animations with Claude. Core functionality must work without those animations. No animation is currently required to complete the foundation milestone.

## Timing and scope

Wait until the Phase 2 shared layout and product components are stable. Use the current UX-SPEC and actual template structure rather than inventing a separate React app. Before work, agree on a small set of template/CSS/JavaScript files so concurrent changes do not collide.

Suitable optional work: restrained product-card entrance, button feedback, or homepage photography transitions. Avoid scroll hijacking, obstructed checkout controls, autoplay sound and animation-dependent navigation.

## Delivery contract

- Provide changed files or a focused diff, setup instructions, dependencies and asset licenses.
- Respect `prefers-reduced-motion`; retain keyboard focus and readable content without JavaScript.
- Keep animations out of pricing, validation, cart persistence, payment and staff authorization logic.
- Do not modify database migrations, secrets, Docker setup or checkout contracts as part of visual work.
- Verify desktop/mobile widths and report performance/accessibility checks actually run.

## Integration checkpoint

Record the baseline commit, owned files and proposed effect before editing. After delivery, inspect changes, run relevant browser/regression checks and create a separate animation commit. Preserve the functional baseline if the animation fails or is disabled.
