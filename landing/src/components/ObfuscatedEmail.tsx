import { useEffect, useState } from 'react';

const DEFAULT_PARTS = ['aslema', 'm3llm', 'cafe'];

// Split an email like "contact@ankaboot.io" into [local, domain, tld].
// The last dot separates the TLD; everything before it (including any
// interior dots) becomes the domain.
function splitEmail(email: string): string[] {
  const [local, rest] = email.split('@');
  if (!rest) return [email, '', ''];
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
      setDecoded(`${parts[0]}@${parts[1]}.${parts[2]}`);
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