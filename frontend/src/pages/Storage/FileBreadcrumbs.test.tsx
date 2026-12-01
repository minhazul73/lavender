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

  it('keeps breadcrumb container noninteractive and provides separate edit path button', () => {
    const setIsEditingPath = vi.fn();
    const onNavigate = vi.fn();

    render(
      <FileBreadcrumbs
        {...baseProps}
        setIsEditingPath={setIsEditingPath}
        onNavigate={onNavigate}
      />
    );

    const trail = screen.getByRole('navigation', { name: 'Breadcrumb' });
    expect(trail).not.toHaveAttribute('role', 'button');
    expect(trail).not.toHaveAttribute('tabindex');

    const editBtn = screen.getByRole('button', { name: 'Edit current path' });
    expect(trail.contains(editBtn)).toBe(false);

    fireEvent.click(editBtn);
    expect(setIsEditingPath).toHaveBeenCalledWith(true);

    const homeSegment = screen.getByRole('button', { name: 'home' });
    fireEvent.click(homeSegment);
    expect(onNavigate).toHaveBeenCalledWith('/home');
    expect(setIsEditingPath).toHaveBeenCalledTimes(1);
  });
});
