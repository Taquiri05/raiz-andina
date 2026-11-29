import { toNestErrors, validateFieldsNatively } from "@hookform/resolvers";

// La versión de @hookform/resolvers instalada reconoce errores de Zod 3.
export function zodResolver(schema) {
  return async (values, _context, options) => {
    const result = await schema.safeParseAsync(values);
    if (result.success) {
      if (options.shouldUseNativeValidation) validateFieldsNatively({}, options);
      return { values: result.data, errors: {} };
    }

    const errors = Object.create(null);
    for (const issue of result.error.issues) {
      const path = issue.path.join(".");
      const fieldIssue = issue.code === "invalid_union" ? issue.errors[0]?.[0] ?? issue : issue;
      errors[path] ??= { type: fieldIssue.code, message: fieldIssue.message };
    }

    return { values: {}, errors: toNestErrors(errors, options) };
  };
}
