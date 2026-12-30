"use client";

import type { Person } from "@/lib/api";
import type { CreditProposal } from "@/lib/api";

export default function CreditDiff({ before, after, people }: {
  before: CreditProposal[];
  after: CreditProposal[];
  people: Person[];
}) {
  const describe = ({ person_id, role }: CreditProposal) => {
    const person = people.find(item => item.id === person_id);
    return `${person ? `${person.first_name} ${person.last_name}` : `Person #${person_id}`} (${role})`;
  };
  const keyOf = (item: CreditProposal) => `${item.person_id}:${item.role}`;
  const oldKeys = new Set(before.map(keyOf));
  const newKeys = new Set(after.map(keyOf));
  const added = after.filter(item => !oldKeys.has(keyOf(item)));
  const removed = before.filter(item => !newKeys.has(keyOf(item)));
  return <div>
    {added.length > 0 && <p><strong>Add:</strong> {added.map(describe).join(", ")}</p>}
    {removed.length > 0 && <p><strong>Remove:</strong> {removed.map(describe).join(", ")}</p>}
    {!added.length && !removed.length && <p>No credit differences.</p>}
  </div>;
}
