/**
 * A random password that meets the backend's rules (8 to 72 characters),
 * made with the browser's secure random numbers. Letters and digits that are
 * easy to mix up (0/O, 1/l/I) are left out, so it can be read out or typed.
 */
const ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789";

export function generatePassword(length = 14): string {
  const limit = 256 - (256 % ALPHABET.length); // avoids a biased pick
  let password = "";
  while (password.length < length) {
    const bytes = crypto.getRandomValues(new Uint8Array(length * 2));
    for (const byte of bytes) {
      if (byte < limit && password.length < length) {
        password += ALPHABET[byte % ALPHABET.length];
      }
    }
  }
  return password;
}
