export interface ServiceItem {
  unit: string;
  name?: string;
  load?: string;
  load_state?: string;
  active?: string;
  active_state?: string;
  sub?: string;
  sub_state?: string;
  description?: string;
  scope?: string;
}

export interface ServicesListResponse {
  services: ServiceItem[];
  count: number;
}

export interface ServiceDetailData {
  name: string;
  user: boolean;
  output: string;
  error?: string;
  active: boolean;
  active_state: string;
  sub_state: string;
  description: string;
  unit_file_state: string;
  since: string;
  tasks: string;
  main_pid: number | null;
  process_name: string;
  memory: string;
  cpu: string;
  docs: string;
}

