import { useState } from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { Modal } from './Modal';

describe('Modal', () => {
  it('renders dialog role and closes on backdrop click or Escape key', () => {
    const onClose = vi.fn();
    const { container } = render(
      <Modal isOpen={true} onClose={onClose} title="Settings">
        <p>Modal content</p>
      </Modal>
    );

    const dialog = screen.getByRole('dialog');
    expect(dialog).toHaveAttribute('aria-modal', 'true');

    // Clicking inside dialog content should not close
    fireEvent.click(screen.getByText('Modal content'));
    expect(onClose).not.toHaveBeenCalled();

    // Clicking backdrop overlay should close
    const overlay = container.querySelector('.modal-overlay') as HTMLElement;
    fireEvent.click(overlay);
    expect(onClose).toHaveBeenCalledTimes(1);

    // Pressing Escape on overlay should close
    fireEvent.keyDown(overlay, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it('prevents closing via backdrop or Escape when disableClose is true', () => {
    const onClose = vi.fn();
    const { container } = render(
      <Modal isOpen={true} onClose={onClose} title="Locked" disableClose={true}>
        <p>Busy</p>
      </Modal>
    );

    const overlay = container.querySelector('.modal-overlay') as HTMLElement;
    fireEvent.click(overlay);
    fireEvent.keyDown(overlay, { key: 'Escape' });
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).not.toHaveBeenCalled();
  });

  it('moves focus into dialog on open, traps Tab navigation, and restores focus on close', () => {
    const Harness = () => {
      const [open, setOpen] = useState(false);
      return (
        <div>
          <button type="button" onClick={() => setOpen(true)}>
            Open Dialog
          </button>
          <Modal isOpen={open} onClose={() => setOpen(false)} title="Focus Test">
            <button type="button">First Action</button>
            <button type="button">Last Action</button>
          </Modal>
        </div>
      );
    };

    render(<Harness />);

    const opener = screen.getByRole('button', { name: 'Open Dialog' });
    opener.focus();
    expect(document.activeElement).toBe(opener);

    fireEvent.click(opener);

    const closeBtn = screen.getByRole('button', { name: 'Close dialog' });
    const lastAction = screen.getByRole('button', { name: 'Last Action' });

    // Initial focus moves inside the dialog
    expect(document.activeElement).toBe(closeBtn);

    // Shift+Tab from first focusable element wraps to last
    fireEvent.keyDown(window, { key: 'Tab', shiftKey: true });
    expect(document.activeElement).toBe(lastAction);

    // Tab from last focusable element wraps to first
    fireEvent.keyDown(window, { key: 'Tab' });
    expect(document.activeElement).toBe(closeBtn);

    // Closing restores focus to the opener
    fireEvent.click(closeBtn);
    expect(document.activeElement).toBe(opener);
  });

  it('keeps focus on dialog when there are no focusable elements inside', () => {
    render(
      <Modal isOpen={true} onClose={vi.fn()}>
        <p>Non-interactive content</p>
      </Modal>
    );

    const dialog = screen.getByRole('dialog');
    expect(document.activeElement).toBe(dialog);

    fireEvent.keyDown(window, { key: 'Tab' });
    expect(document.activeElement).toBe(dialog);
  });
});
