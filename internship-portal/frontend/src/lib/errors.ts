/** Human-readable message for any thrown value (ApiError messages come from the API envelope). */
export function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "An unexpected error occurred.";
}
