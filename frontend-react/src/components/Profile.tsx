import { useEffect, useState } from 'react';
import type { ProfileSummary } from '@rja/shared-types';
import { invoke, messageOf } from '../api';

export function Profile() {
  const [profile, setProfile] = useState<ProfileSummary | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    invoke('profile', {}).then(setProfile, (problem) => setError(messageOf(problem)));
  }, []);

  if (error)
    return (
      <p role="alert" className="error">
        {error}
      </p>
    );
  if (!profile) return <p role="status">Loading...</p>;
  return (
    <section>
      <p>Every draft is built from these facts. Check them, and change data/profile.json if one is wrong.</p>
      {profile.unverified.length > 0 && (
        <div className="warning" role="note">
          <strong>Fill these in data/profile.json before you send anything:</strong>
          <ul>
            {profile.unverified.map((key) => (
              <li key={key}>
                {key}: {profile.availability[key.split('.')[1] ?? '']}
              </li>
            ))}
          </ul>
        </div>
      )}
      <h3>
        {profile.name}, {profile.location}
      </h3>
      <ul>
        {profile.education.map((item) => (
          <li key={item.school}>
            {item.degree}, {item.school}, {item.dates}, {item.grade}
          </li>
        ))}
      </ul>
      <h4>Facts</h4>
      <ul>
        {profile.facts.map((fact) => (
          <li key={fact.id}>
            {fact.text} <span className="note">({fact.org})</span>
          </li>
        ))}
      </ul>
      <h4>Skills</h4>
      <p>{profile.skills.join(', ')}</p>
    </section>
  );
}
