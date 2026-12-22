import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Button } from './Button';

describe('Button', () => {
  it('applies size and variant classes for xs, sm, and md', () => {
    const { rerender } = render(
      <Button variant="primary" size="xs">
        Tiny
      </Button>
    );
    expect(screen.getByRole('button', { name: 'Tiny' })).toHaveClass('btn', 'btn-primary', 'btn-xs');

    rerender(
      <Button variant="secondary" size="sm">
        Small
      </Button>
    );
    expect(screen.getByRole('button', { name: 'Small' })).toHaveClass('btn', 'btn-secondary', 'btn-sm');

    rerender(
      <Button variant="danger" size="md">
        Medium
      </Button>
    );
    const med = screen.getByRole('button', { name: 'Medium' });
    expect(med).toHaveClass('btn', 'btn-danger');
    expect(med).not.toHaveClass('btn-xs');
    expect(med).not.toHaveClass('btn-sm');
  });

  it('disables button and shows spinner when loading', () => {
    render(<Button loading>Saving</Button>);
    const btn = screen.getByRole('button', { name: 'Saving' });
    expect(btn).toBeDisabled();
    expect(btn.querySelector('.animate-spin')).toBeInTheDocument();
  });
});
