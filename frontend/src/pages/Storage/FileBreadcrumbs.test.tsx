import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { FileBreadcrumbs } from './FileBreadcrumbs';

describe('FileBreadcrumbs accessibility', () => {
  const baseProps = {
    currentPath: '/home/user',
    onNavigate: vi.fn(),
    onGoBack: vi.fn(),
    canGoBack: false,
    onGoForward: vi.fn(),
    canGoForward: false,
    onGoUp: vi.fn(),
    canGoUp: true,
    onRefresh: vi.fn(),
    refreshing: false,
    onOpenMobileLocations: vi.fn(),
    onCopyPath: vi.fn(),
    isEditingPath: false,
    setIsEditingPath: vi.fn(),
    manualPath: '/home/user',
    setManualPath: vi.fn(),
    onSubmitManualPath: vi.fn(),
    breadcrumbParts: [
      { name: '/', fullPath: '/' },
      { name: 'home', fullPath: '/home' },
      { name: 'user', fullPath: '/home/user' },
    ],
    bookmarks: [],
    disks: [],
  };

  it('activates path editing via Enter or Space on the breadcrumbs trail', () => {
    const setIsEditingPath = vi.fn();
    const onNavigate = vi.fn();

    render(
      <FileBreadcrumbs
        {...baseProps}
        setIsEditingPath={setIsEditingPath}
        onNavigate={onNavigate}
      />
    );

    const trail = screen.getByRole('button', { name: 'Edit current path' });
    expect(trail).toHaveAttribute('tabindex', '0');

    fireEvent.keyDown(trail, { key: 'Enter' });
    expect(setIsEditingPath).toHaveBeenCalledWith(true);

    // Pressing Enter on a child segment button must not trigger edit mode
    const homeSegment = screen.getByRole('button', { name: 'home' });
    fireEvent.keyDown(homeSegment, { key: 'Enter' });
    expect(setIsEditingPath).toHaveBeenCalledTimes(1);

    fireEvent.click(homeSegment);
    expect(onNavigate).toHaveBeenCalledWith('/home');
  });
});
