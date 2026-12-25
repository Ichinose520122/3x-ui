import { useMemo } from 'react';
import { Table } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import ClientColumnPicker from '@/pages/clients/ClientColumnPicker';
import {
  clientColumnOptions,
  hideClientColumns,
  useHiddenClientColumns,
} from '@/pages/clients/columnVisibility';

interface Row {
  email: string;
}

function ClientsTable({ hasGroups = true }: { hasGroups?: boolean }) {
  const [hidden, setHidden] = useHiddenClientColumns();
  const base = useMemo<ColumnsType<Row>>(
    () => [
      { title: 'Actions', key: 'actions', render: () => 'act' },
      { title: 'Enabled', key: 'enable', render: () => 'on' },
      { title: 'Online', key: 'online', render: () => 'on' },
      { title: 'Client', key: 'email', dataIndex: 'email' },
      { title: 'Group', key: 'group', hidden: !hasGroups, render: () => 'g' },
      { title: 'Speed', key: 'speed', render: () => '—' },
      { title: 'Remaining', key: 'remaining', render: () => '1 GB' },
    ],
    [hasGroups],
  );
  return (
    <>
      <ClientColumnPicker
        options={clientColumnOptions(base)}
        hidden={hidden}
        onChange={setHidden}
      />
      <Table<Row>
        rowKey="email"
        columns={hideClientColumns(base, hidden)}
        dataSource={[{ email: 'alice' }]}
        pagination={false}
      />
    </>
  );
}

function headers(): string[] {
  return Array.from(document.querySelectorAll('thead th')).map((th) => th.textContent ?? '');
}

function openPicker(): HTMLElement {
  fireEvent.click(screen.getByRole('button', { name: /Columns/ }));
  return document.querySelector('.ant-dropdown') as HTMLElement;
}

function tick(menu: HTMLElement, label: string) {
  fireEvent.click(within(menu).getByRole('checkbox', { name: label }));
}

afterEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

describe('clients column picker', () => {
  it('keeps a column the admin hid hidden on the next visit', () => {
    const first = render(<ClientsTable />);
    tick(openPicker(), 'Speed');
    expect(headers()).toEqual(['Actions', 'Enabled', 'Online', 'Client', 'Group', 'Remaining']);
    first.unmount();

    render(<ClientsTable />);
    expect(headers()).toEqual(['Actions', 'Enabled', 'Online', 'Client', 'Group', 'Remaining']);
  });

  it('stays open while columns are ticked, so several can be changed in one go', () => {
    render(<ClientsTable />);
    const menu = openPicker();
    tick(menu, 'Speed');
    tick(menu, 'Remaining');

    expect(menu.classList.contains('ant-dropdown-hidden')).toBe(false);
    expect(headers()).toEqual(['Actions', 'Enabled', 'Online', 'Client', 'Group']);
  });

  it('never hides or offers the client column, even from a tampered stored value', () => {
    localStorage.setItem('clientsHiddenColumns', JSON.stringify(['email', 'speed', 'gone']));
    render(<ClientsTable />);

    expect(headers()).toEqual(['Actions', 'Enabled', 'Online', 'Client', 'Group', 'Remaining']);
    expect(within(openPicker()).queryByRole('checkbox', { name: 'Client' })).toBeNull();
  });

  it('falls back to all columns when the stored value is not valid JSON', () => {
    localStorage.setItem('clientsHiddenColumns', '{not json');
    render(<ClientsTable />);
    expect(headers()).toEqual([
      'Actions',
      'Enabled',
      'Online',
      'Client',
      'Group',
      'Speed',
      'Remaining',
    ]);
  });

  it('keeps Group hidden through edits made while no groups exist', () => {
    localStorage.setItem('clientsHiddenColumns', JSON.stringify(['group']));
    const noGroups = render(<ClientsTable hasGroups={false} />);
    const menu = openPicker();
    expect(within(menu).queryByRole('checkbox', { name: 'Group' })).toBeNull();
    tick(menu, 'Speed');
    noGroups.unmount();

    render(<ClientsTable hasGroups />);
    expect(headers()).toEqual(['Actions', 'Enabled', 'Online', 'Client', 'Remaining']);
  });

  it('keeps each of the four controls independent after splitting the merged columns', () => {
    localStorage.setItem('clientsHiddenColumns', JSON.stringify(['actionsEnable', 'statusSpeed']));
    render(<ClientsTable />);
    expect(headers()).toEqual(['Client', 'Group', 'Remaining']);
    const menu = openPicker();
    tick(menu, 'Enabled');
    tick(menu, 'Speed');
    expect(headers()).toEqual(['Enabled', 'Client', 'Group', 'Speed', 'Remaining']);
    tick(menu, 'Actions');
    tick(menu, 'Online');
    expect(headers()).toEqual([
      'Actions',
      'Enabled',
      'Online',
      'Client',
      'Group',
      'Speed',
      'Remaining',
    ]);
  });

  it('persists actions separately from enable and tolerates blocked storage', () => {
    const first = render(<ClientsTable />);
    tick(openPicker(), 'Actions');
    expect(headers()).not.toContain('Actions');
    first.unmount();

    const second = render(<ClientsTable />);
    expect(headers()).not.toContain('Actions');
    expect(headers()).toContain('Enabled');
    second.unmount();

    localStorage.clear();
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('Quota exceeded', 'QuotaExceededError');
    });
    render(<ClientsTable />);
    tick(openPicker(), 'Remaining');
    expect(headers()).not.toContain('Remaining');
  });
});
