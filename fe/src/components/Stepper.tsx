interface StepperProps {
  steps: string[];
  /** Zero-based index of the current step. */
  current: number;
}

/** Shows where you are in a multi-step form. */
export function Stepper({ steps, current }: StepperProps) {
  return (
    <nav aria-label="Progress">
      <p className="stepper__summary">
        Step {current + 1} of {steps.length}: {steps[current]}
      </p>
      <ol className="stepper">
        {steps.map((label, index) => {
          const state =
            index < current ? "done" : index === current ? "current" : "todo";
          return (
            <li
              key={label}
              className={`stepper__item stepper__item--${state}`}
              aria-current={state === "current" ? "step" : undefined}
            >
              <span className="stepper__dot" aria-hidden="true">
                {state === "done" ? "✓" : index + 1}
              </span>
              <span className="stepper__label">{label}</span>
              {state === "done" && <span className="sr-only"> (done)</span>}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
