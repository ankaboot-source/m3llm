import { useEffect, useState } from 'react';

const DEFAULT_PARTS = ['aslema', 'm3llm', 'cafe'];

// Split an email like "contact@ankaboot.io" into [local, domain, tld].
// For domains with multiple dots, the last dot separates the TLD; the rest
// is rejoined into the domain so btoa/atob round-trip is lossless.
function splitEmail(email: string): string[] {
  const [local, rest] = email.split('@');
  const lastDot = rest.lastIndexOf('.');
  return [local, rest.slice(0, lastDot), rest.slice(lastDot + 1)];
}

export default function ObfuscatedEmail({
  className,
  email,
}: {
  className?: string;
  email?: string;
}) {
  const [decoded, setDecoded] = useState('');

  useEffect(() => {
    try {
      const parts = email ? splitEmail(email) : DEFAULT_PARTS;
      const b64 = btoa(parts.join('\u0000'));
      const d = atob(b64).split('\u0000');
      setDecoded(`${d[0]}@${d[1]}.${d[2]}`);
    } catch {
      setDecoded('');
    }
  }, [email]);

  return (
    <a
      href={decoded ? `mailto:${decoded}` : '#'}
      className={className}
      onClick={(e) => {
        if (!decoded) e.preventDefault();
      }}
    >
      {decoded || 'Email'}
    </a>
  );
}