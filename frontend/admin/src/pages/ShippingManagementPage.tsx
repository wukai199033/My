import { useEffect, useMemo, useRef, useState, type ChangeEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import dayjs, { type Dayjs } from 'dayjs';
import * as XLSX from 'xlsx';
import {
  Alert,
  Button,
  Card,
  DatePicker,
  Input,
  Modal,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Typography,
} from 'antd';
import { DownloadOutlined, PrinterOutlined, UploadOutlined } from '@ant-design/icons';
import type {
  BatchShipImportPreviewItem,
  BatchShipImportPreviewResult,
  BatchShipPayload,
  BatchShipResult,
  LogisticsCompanyOption,
  Order,
  ShipAddressOption,
  WaybillPrintResult,
} from '../api';
import { formatCurrency, logisticsApi, ordersApi } from '../api';
import { appMessage } from '../feedback';
import { formatShipAddressLabel } from '../logistics';

type BatchShipMode = 'manual' | 'auto';

interface ImportedManualOrder {
  order_id: number;
  order_no: string;
  customer_name: string;
  tracking_number: string;
}

type PrintWaybillFilter = 'all' | 'printed' | 'unprinted';
type ImportPreviewFilter = 'all' | 'failed' | 'shippable';

type ShippedRangeValue = [Dayjs | null, Dayjs | null] | null;
const importPreviewTableScroll = { y: 420 } as const;

const statusColorMap: Record<string, string> = {
  pending: 'gold',
  paid: 'blue',
  shipped: 'purple',
  completed: 'green',
  closed: 'default',
  refunded: 'red',
  success: 'green',
  refund: 'orange',
};

export default function ShippingManagementPage() {
  const queryClient = useQueryClient();
  const importInputRef = useRef<HTMLInputElement | null>(null);
  const manualListRef = useRef<HTMLDivElement | null>(null);
  const printPopupRef = useRef<Window | null>(null);

  const [activeTab, setActiveTab] = useState<'ship' | 'print'>('ship');
  const [shipKeyword, setShipKeyword] = useState('');
  const [printKeyword, setPrintKeyword] = useState('');
  const [shipPage, setShipPage] = useState(1);
  const [printPage, setPrintPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [batchShipMode, setBatchShipMode] = useState<BatchShipMode>('manual');
  const [batchCompanyId, setBatchCompanyId] = useState<number | undefined>();
  const [batchAddressId, setBatchAddressId] = useState<number | undefined>();
  const [shipSelectedRowKeys, setShipSelectedRowKeys] = useState<number[]>([]);
  const [printSelectedRowKeys, setPrintSelectedRowKeys] = useState<number[]>([]);
  const [manualTrackingMap, setManualTrackingMap] = useState<Record<number, string>>({});
  const [shipAddressLabels, setShipAddressLabels] = useState<Record<number, string>>({});
  const [batchShipResult, setBatchShipResult] = useState<BatchShipResult | null>(null);
  const [importPreview, setImportPreview] = useState<BatchShipImportPreviewResult | null>(null);
  const [importedManualOrders, setImportedManualOrders] = useState<ImportedManualOrder[]>([]);
  const [importPreviewFilter, setImportPreviewFilter] = useState<ImportPreviewFilter>('all');
  const [bulkLogisticsCompanyNote, setBulkLogisticsCompanyNote] = useState('');
  const [bulkTrackingPrefix, setBulkTrackingPrefix] = useState('');
  const [focusedFailedOrderIds, setFocusedFailedOrderIds] = useState<number[]>([]);
  const [printLinkedOrderNos, setPrintLinkedOrderNos] = useState<string[]>([]);
  const [printLogisticsCompanyId, setPrintLogisticsCompanyId] = useState<number | undefined>();
  const [printWaybillFilter, setPrintWaybillFilter] = useState<PrintWaybillFilter>('unprinted');
  const [printShippedRange, setPrintShippedRange] = useState<ShippedRangeValue>(null);

  const logisticsCompaniesQuery = useQuery({ queryKey: ['enabled-logistics-companies'], queryFn: logisticsApi.listEnabledCompanies });
  const shipAddressesQuery = useQuery({ queryKey: ['ship-address-options'], queryFn: logisticsApi.listShipAddressOptions });
  const shipOrdersQuery = useQuery({
    queryKey: ['shipping-management', 'ship', shipKeyword, shipPage, pageSize],
    queryFn: () => ordersApi.listOrders({ keyword: shipKeyword, status: 'paid', page: shipPage, page_size: pageSize, sort_by: 'created_at', sort_order: 'desc' }),
  });
  const printOrdersQuery = useQuery({
    queryKey: [
      'shipping-management',
      'print',
      printKeyword,
      printPage,
      pageSize,
      printLogisticsCompanyId,
      printWaybillFilter,
      printShippedRange?.[0]?.toISOString(),
      printShippedRange?.[1]?.toISOString(),
      printLinkedOrderNos.join(','),
    ],
    queryFn: () =>
      ordersApi.listOrders({
        keyword: printKeyword || undefined,
        status: 'shipped',
        page: printPage,
        page_size: pageSize,
        sort_by: 'created_at',
        sort_order: 'desc',
        logistics_company_id: printLogisticsCompanyId,
        is_waybill_printed:
          printWaybillFilter === 'all' ? undefined : printWaybillFilter === 'printed',
        shipped_start_at: printShippedRange?.[0] ? printShippedRange[0].startOf('day').toISOString() : undefined,
        shipped_end_at: printShippedRange?.[1] ? printShippedRange[1].endOf('day').toISOString() : undefined,
        order_nos: printLinkedOrderNos.length ? printLinkedOrderNos.join(',') : undefined,
      }),
  });

  useEffect(() => {
    const loadLabels = async () => {
      const options = shipAddressesQuery.data || [];
      const entries = await Promise.all(options.map(async (item) => [item.id, `${item.is_default ? '[默认] ' : ''}${formatShipAddressLabel(item)}`] as const));
      setShipAddressLabels(Object.fromEntries(entries));
    };
    void loadLabels();
  }, [shipAddressesQuery.data]);

  const shipAddressOptions = useMemo(() => shipAddressesQuery.data || [], [shipAddressesQuery.data]);
  const logisticsCompanyOptions = useMemo(() => logisticsCompaniesQuery.data || [], [logisticsCompaniesQuery.data]);
  const defaultShipAddress = shipAddressOptions.find((item) => item.is_default) || shipAddressOptions[0];

  useEffect(() => {
    if (!defaultShipAddress) {
      if (batchAddressId !== undefined) {
        setBatchAddressId(undefined);
      }
      return;
    }
    if (!batchAddressId || !shipAddressOptions.some((item) => item.id === batchAddressId)) {
      setBatchAddressId(defaultShipAddress.id);
    }
  }, [batchAddressId, defaultShipAddress, shipAddressOptions]);

  useEffect(() => {
    if (!logisticsCompanyOptions.length) {
      if (batchCompanyId !== undefined) {
        setBatchCompanyId(undefined);
      }
      return;
    }
    if (!batchCompanyId || !logisticsCompanyOptions.some((item) => item.id === batchCompanyId)) {
      setBatchCompanyId(logisticsCompanyOptions[0].id);
    }
  }, [batchCompanyId, logisticsCompanyOptions]);

  const shipOrders = useMemo(() => shipOrdersQuery.data?.items || [], [shipOrdersQuery.data?.items]);
  const printOrders = useMemo(
    () => (printOrdersQuery.data?.items || []).filter((item) => Boolean(item.tracking_number)),
    [printOrdersQuery.data],
  );
  const selectedShipOrders = useMemo(
    () => shipOrders.filter((item) => shipSelectedRowKeys.includes(item.id)),
    [shipOrders, shipSelectedRowKeys],
  );
  const selectedPrintableOrders = useMemo(
    () => printOrders.filter((item) => printSelectedRowKeys.includes(item.id) && !item.is_waybill_printed),
    [printOrders, printSelectedRowKeys],
  );

  useEffect(() => {
    if (!printLinkedOrderNos.length) {
      return;
    }
    const linkedIds = printOrders
      .filter((item) => printLinkedOrderNos.includes(item.order_no))
      .map((item) => item.id);
    if (linkedIds.length) {
      setPrintSelectedRowKeys(linkedIds);
    }
  }, [printLinkedOrderNos, printOrders]);

  useEffect(() => {
    if (importedManualOrders.length) {
      return;
    }
    setManualTrackingMap((previous) => {
      const next = Object.fromEntries(
        selectedShipOrders.map((item) => [item.id, previous[item.id] || item.tracking_number || '']),
      );
      const previousEntries = Object.entries(previous);
      const nextEntries = Object.entries(next);
      if (
        previousEntries.length === nextEntries.length
        && nextEntries.every(([key, value]) => previous[Number(key)] === value)
      ) {
        return previous;
      }
      return next;
    });
  }, [selectedShipOrders, importedManualOrders.length]);

  const batchShipMutation = useMutation({
    mutationFn: (payload: BatchShipPayload) => ordersApi.batchShip(payload),
    onSuccess: (result) => {
      setBatchShipResult(result);
      setImportedManualOrders([]);
      setShipSelectedRowKeys((previous) => previous.filter((id) => !result.items.some((item) => item.success && item.order_id === id)));
      const successfulOrderNos = result.items
        .filter((item) => item.success && item.order_no && item.tracking_number)
        .map((item) => item.order_no as string);
      if (successfulOrderNos.length) {
        setActiveTab('print');
        setPrintKeyword('');
        setPrintPage(1);
        setPrintWaybillFilter('unprinted');
        setPrintLinkedOrderNos(successfulOrderNos);
      }
      queryClient.invalidateQueries({ queryKey: ['orders'] });
      queryClient.invalidateQueries({ queryKey: ['shipping-management'] });
      if (result.success_count) {
        appMessage.success(`批量发货完成，成功 ${result.success_count} 单，失败 ${result.failure_count} 单`);
      } else {
        appMessage.warning('批量发货未成功，请检查失败明细');
      }
    },
  });

  const printWaybillMutation = useMutation({
    mutationFn: (orderIds: number[]) => logisticsApi.printWaybill({ order_ids: orderIds }),
    onSuccess: (result: WaybillPrintResult) => {
      const popup = printPopupRef.current;
      if (popup) {
        popup.document.open();
        popup.document.write(result.html);
        popup.document.close();
        window.setTimeout(() => popup.print(), 250);
        printPopupRef.current = null;
      }
      appMessage.success(`已生成 ${result.printed_count} 张电子面单`);
      setPrintSelectedRowKeys([]);
      queryClient.invalidateQueries({ queryKey: ['orders'] });
      queryClient.invalidateQueries({ queryKey: ['shipping-management'] });
    },
  });

  const previewImportMutation = useMutation({
    mutationFn: (file: File) => ordersApi.previewBatchShipImport(file),
    onSuccess: (result) => {
      setImportPreview(result);
      setImportPreviewFilter('all');
      setBulkLogisticsCompanyNote('');
      if (!result.shippable_count) {
        appMessage.warning('导入完成，但没有可发货的有效记录');
      }
    },
  });

  const effectiveManualOrders = useMemo<ImportedManualOrder[]>(() => {
    if (importedManualOrders.length) {
      return importedManualOrders;
    }
    return selectedShipOrders.map((item) => ({
      order_id: item.id,
      order_no: item.order_no,
      customer_name: item.customer_name || `客户 #${item.customer_id}`,
      tracking_number: manualTrackingMap[item.id] || item.tracking_number || '',
    }));
  }, [importedManualOrders, manualTrackingMap, selectedShipOrders]);

  const recalculateImportPreview = (preview: BatchShipImportPreviewResult): BatchShipImportPreviewResult => {
    const items = preview.items.map((item) => {
      const normalizedTracking = (item.tracking_number || '').trim();
      const immutableFailure =
        item.detail === '文件中存在重复订单 ID，请仅保留一行' ||
        item.detail === '订单不存在' ||
        item.detail === '订单 ID 无效';
      if (immutableFailure) {
        return { ...item, tracking_number: normalizedTracking, shippable: false };
      }
      if (!item.matched) {
        return { ...item, tracking_number: normalizedTracking, shippable: false };
      }
      if (!normalizedTracking) {
        return { ...item, tracking_number: '', shippable: false, detail: '运单号为空' };
      }
      if (item.order_status !== 'paid') {
        return { ...item, tracking_number: normalizedTracking, shippable: false, detail: '订单不是已支付状态' };
      }
      if (item.shipping_status === 'shipped') {
        return { ...item, tracking_number: normalizedTracking, shippable: false, detail: '订单已发货' };
      }
      return { ...item, tracking_number: normalizedTracking, shippable: true, detail: '可导入' };
    });
    const matchedCount = items.filter((item) => item.matched).length;
    const shippableCount = items.filter((item) => item.shippable).length;
    return {
      ...preview,
      items,
      matched_count: matchedCount,
      shippable_count: shippableCount,
      failed_count: items.length - shippableCount,
    };
  };

  const filteredImportPreviewItems = useMemo(() => {
    if (!importPreview) {
      return [];
    }
    if (importPreviewFilter === 'failed') {
      return importPreview.items.filter((item) => !item.shippable);
    }
    if (importPreviewFilter === 'shippable') {
      return importPreview.items.filter((item) => item.shippable);
    }
    return importPreview.items;
  }, [importPreview, importPreviewFilter]);

  const failedImportPreviewCount = useMemo(
    () => (importPreview?.items || []).filter((item) => !item.shippable).length,
    [importPreview],
  );

  const failedVisibleImportPreviewItems = useMemo(
    () => filteredImportPreviewItems.filter((item) => !item.shippable),
    [filteredImportPreviewItems],
  );

  const exportToExcel = (rows: Array<Record<string, unknown>>, filePrefix: string) => {
    const worksheet = XLSX.utils.json_to_sheet(rows.length ? rows : [{ detail: '暂无可导出数据' }]);
    const workbook = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(workbook, worksheet, 'sheet1');
    XLSX.writeFile(workbook, `${filePrefix}-${dayjs().format('YYYYMMDD-HHmmss')}.xlsx`);
  };

  const downloadBatchShipTemplate = () => {
    const rows = effectiveManualOrders.length
      ? effectiveManualOrders.map((item) => ({
          order_id: item.order_id,
          order_no: item.order_no,
          customer_name: item.customer_name,
          tracking_number: item.tracking_number,
          note: '请填写 tracking_number 后上传预览',
        }))
      : shipOrders.map((item) => ({
          order_id: item.id,
          order_no: item.order_no,
          customer_name: item.customer_name || '',
          tracking_number: item.tracking_number || '',
          note: '请填写 tracking_number 后上传预览',
        }));
    const worksheet = XLSX.utils.json_to_sheet(rows.length ? rows : [{ order_id: '', order_no: '', customer_name: '', tracking_number: '', note: '请填写 tracking_number 后上传预览' }]);
    const workbook = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(workbook, worksheet, 'batch_ship');
    XLSX.writeFile(workbook, `shipping-management-template-${Date.now()}.xlsx`);
  };

  const triggerImport = () => {
    importInputRef.current?.click();
  };

  const handleImportFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) {
      return;
    }
    previewImportMutation.mutate(file);
  };

  const confirmImportPreview = () => {
    if (!importPreview) {
      return;
    }
    const validOrders = importPreview.items
      .filter((item) => item.shippable && item.order_id && item.order_no && item.tracking_number)
      .map((item) => ({
        order_id: item.order_id as number,
        order_no: item.order_no as string,
        customer_name: item.customer_name || `订单 ${item.order_no}`,
        tracking_number: item.tracking_number as string,
      }));
    if (!validOrders.length) {
      appMessage.warning('没有可确认导入的发货数据');
      return;
    }
    setImportedManualOrders(validOrders);
    setBatchShipMode('manual');
    setShipSelectedRowKeys((previous) => Array.from(new Set([...previous, ...validOrders.map((item) => item.order_id)])));
    setImportPreview(null);
    appMessage.success(`已确认导入 ${validOrders.length} 条待发货记录`);
  };

  const updateImportPreviewTracking = (rowNo: number, value: string) => {
    setImportPreview((previous) => {
      if (!previous) {
        return previous;
      }
      return recalculateImportPreview({
        ...previous,
        items: previous.items.map((item) => (item.row_no === rowNo ? { ...item, tracking_number: value } : item)),
      });
    });
  };

  const exportImportPreviewFailures = () => {
    if (!importPreview) {
      return;
    }
    const failedRows = importPreview.items
      .filter((item) => !item.shippable)
      .map((item) => ({
        row_no: item.row_no,
        order_id: item.order_id || '',
        order_no: item.order_no || '',
        customer_name: item.customer_name || '',
        tracking_number: item.tracking_number || '',
        logistics_company_note: item.logistics_company_note || '',
        detail: item.detail,
      }));
    exportToExcel(failedRows, 'batch-ship-import-failures');
  };

  const exportImportRefillTemplate = () => {
    if (!importPreview) {
      return;
    }
    const rows = importPreview.items
      .filter((item) => !item.shippable && item.order_id && item.order_no)
      .map((item) => ({
        order_id: item.order_id,
        order_no: item.order_no,
        customer_name: item.customer_name || '',
        tracking_number: item.tracking_number || '',
        logistics_company_note: item.logistics_company_note || '',
        note: item.detail,
      }));
    exportToExcel(rows, 'batch-ship-refill-template');
  };

  const exportGroupedImportPreviewFailures = () => {
    if (!importPreview) {
      return;
    }
    const groupedRows = importPreview.items
      .filter((item) => !item.shippable)
      .sort((left, right) => left.detail.localeCompare(right.detail, 'zh-CN'))
      .map((item) => ({
        failure_reason: item.detail,
        row_no: item.row_no,
        order_id: item.order_id || '',
        order_no: item.order_no || '',
        customer_name: item.customer_name || '',
        tracking_number: item.tracking_number || '',
        logistics_company_note: item.logistics_company_note || '',
      }));
    exportToExcel(groupedRows, 'batch-ship-import-failures-grouped');
  };

  const startBatchShipping = () => {
    if (!batchAddressId) {
      appMessage.warning('请选择统一发货地址');
      return;
    }
    if (!batchCompanyId) {
      appMessage.warning('请选择物流公司');
      return;
    }
    if (batchShipMode === 'auto') {
      if (!selectedShipOrders.length) {
        appMessage.warning('自动获取运单号模式下，请先勾选待发货订单');
        return;
      }
      batchShipMutation.mutate({
        logistics_company_id: batchCompanyId,
        ship_address_id: batchAddressId,
        auto_fetch: true,
        orders: selectedShipOrders.map((item) => ({ order_id: item.id })),
      });
      return;
    }

    if (!effectiveManualOrders.length) {
      appMessage.warning('请先选择订单或导入 Excel');
      return;
    }
    const missing = effectiveManualOrders.filter((item) => !item.tracking_number.trim());
    if (missing.length) {
      appMessage.warning('请补齐所有运单号后再发货');
      return;
    }
    batchShipMutation.mutate({
      logistics_company_id: batchCompanyId,
      ship_address_id: batchAddressId,
      auto_fetch: false,
      orders: effectiveManualOrders.map((item) => ({
        order_id: item.order_id,
        tracking_number: item.tracking_number,
      })),
    });
  };

  const startWaybillPrinting = () => {
    if (!selectedPrintableOrders.length) {
      appMessage.warning('请先选择待打印面单订单');
      return;
    }
    printPopupRef.current = window.open('about:blank', '_blank', 'noopener,noreferrer');
    printWaybillMutation.mutate(selectedPrintableOrders.map((item) => item.id));
  };

  const exportBatchShipFailures = () => {
    const failedRows = (batchShipResult?.items || [])
      .filter((item) => !item.success)
      .map((item) => ({
        order_id: item.order_id,
        order_no: item.order_no || '',
        tracking_number: item.tracking_number || '',
        detail: item.detail,
      }));
    exportToExcel(failedRows, 'batch-ship-result-failures');
  };

  const exportGroupedBatchShipFailures = () => {
    const groupedRows = (batchShipResult?.items || [])
      .filter((item) => !item.success)
      .sort((left, right) => left.detail.localeCompare(right.detail, 'zh-CN'))
      .map((item) => ({
        failure_reason: item.detail,
        order_id: item.order_id,
        order_no: item.order_no || '',
        tracking_number: item.tracking_number || '',
      }));
    exportToExcel(groupedRows, 'batch-ship-result-failures-grouped');
  };

  const exportBatchShipRefillTemplate = () => {
    const rows = (batchShipResult?.items || [])
      .filter((item) => !item.success && item.order_no)
      .map((item) => ({
        order_id: item.order_id,
        order_no: item.order_no || '',
        tracking_number: item.tracking_number || '',
        logistics_company_note: '',
        note: item.detail,
      }));
    exportToExcel(rows, 'batch-ship-result-refill-template');
  };

  const clearFailedImportPreviewItems = () => {
    setImportPreview((previous) => {
      if (!previous) {
        return previous;
      }
      const nextPreview = recalculateImportPreview({
        ...previous,
        items: previous.items.filter((item) => item.shippable),
      });
      setImportPreviewFilter('all');
      return nextPreview;
    });
  };

  const applyBulkLogisticsCompanyNote = () => {
    const normalizedNote = bulkLogisticsCompanyNote.trim();
    if (!normalizedNote) {
      appMessage.warning('请先输入物流公司备注');
      return;
    }
    setImportPreview((previous) => {
      if (!previous) {
        return previous;
      }
      const visibleRowNos = new Set(filteredImportPreviewItems.map((item) => item.row_no));
      return {
        ...previous,
        items: previous.items.map((item) =>
          visibleRowNos.has(item.row_no)
            ? { ...item, logistics_company_note: normalizedNote }
            : item,
        ),
      };
    });
    appMessage.success(`已将物流公司备注应用到当前列表中的 ${filteredImportPreviewItems.length} 条记录`);
  };

  const applyBulkTrackingPrefix = () => {
    const prefix = bulkTrackingPrefix.trim();
    if (!prefix) {
      appMessage.warning('请先输入运单号前缀');
      return;
    }
    if (!failedVisibleImportPreviewItems.length) {
      appMessage.warning('当前视图没有可处理的失败项');
      return;
    }
    setImportPreview((previous) => {
      if (!previous) {
        return previous;
      }
      const visibleFailedRowNos = new Set(failedVisibleImportPreviewItems.map((item) => item.row_no));
      return recalculateImportPreview({
        ...previous,
        items: previous.items.map((item) => {
          if (!visibleFailedRowNos.has(item.row_no)) {
            return item;
          }
          const original = (item.tracking_number || '').trim();
          if (!original) {
            return item;
          }
          const normalized = `${prefix}${original.replace(/^[A-Za-z]+[-_]?/, '')}`;
          return { ...item, tracking_number: normalized };
        }),
      });
    });
    appMessage.success(`已为当前失败视图中的 ${failedVisibleImportPreviewItems.length} 条记录批量应用运单号前缀`);
  };

  const requeueBatchShipFailures = () => {
    const failedOrders = (batchShipResult?.items || [])
      .filter((item) => !item.success && item.order_no)
      .map((item) => ({
        order_id: item.order_id,
        order_no: item.order_no || '',
        customer_name: item.order_no || `订单 ${item.order_id}`,
        tracking_number: item.tracking_number || '',
      }));
    if (!failedOrders.length) {
      appMessage.warning('当前没有可重新加入的失败项');
      return;
    }
    setActiveTab('ship');
    setShipPage(1);
    setBatchShipMode('manual');
    setImportedManualOrders(failedOrders);
    setShipSelectedRowKeys((previous) => Array.from(new Set([...previous, ...failedOrders.map((item) => item.order_id)])));
    setFocusedFailedOrderIds(failedOrders.map((item) => item.order_id));
    window.setTimeout(() => {
      manualListRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 120);
    appMessage.success(`已将 ${failedOrders.length} 条失败项重新加入待发货清单`);
  };

  const updateManualTracking = (orderId: number, value: string) => {
    if (importedManualOrders.length) {
      setImportedManualOrders((previous) =>
        previous.map((item) => (item.order_id === orderId ? { ...item, tracking_number: value } : item)),
      );
      return;
    }
    setManualTrackingMap((previous) => ({ ...previous, [orderId]: value }));
  };

  const shipColumns = [
    { title: '订单号', dataIndex: 'order_no' },
    {
      title: '客户',
      key: 'customer',
      render: (_: unknown, record: Order) => (
        <div>
          <Typography.Text strong>{record.customer_name || `客户 #${record.customer_id}`}</Typography.Text>
          <br />
          <Typography.Text type="secondary">{record.customer_account || `客户 ID：${record.customer_id}`}</Typography.Text>
        </div>
      ),
    },
    {
      title: '收件信息',
      key: 'delivery',
      render: (_: unknown, record: Order) => (
        <div>
          <Typography.Text>{[record.delivery_contact, record.delivery_phone].filter(Boolean).join(' ') || '--'}</Typography.Text>
          <br />
          <Typography.Text type="secondary">{[record.delivery_province, record.delivery_city, record.delivery_district, record.delivery_detail].filter(Boolean).join('') || '--'}</Typography.Text>
        </div>
      ),
    },
    { title: '金额', dataIndex: 'payable_amount', render: (value: number | string) => formatCurrency(value) },
    { title: '支付状态', dataIndex: 'payment_status', render: (value: string) => <Tag color={statusColorMap[value] || 'default'}>{value}</Tag> },
  ];

  const printColumns = [
    { title: '订单号', dataIndex: 'order_no' },
    { title: '客户', dataIndex: 'customer_name', render: (value: string | null | undefined, record: Order) => value || `客户 #${record.customer_id}` },
    { title: '物流公司', dataIndex: ['logistics_company', 'name'], render: (value: string | undefined) => value || '--' },
    { title: '运单号', dataIndex: 'tracking_number', render: (value: string | undefined) => value || '--' },
    { title: '面单状态', dataIndex: 'is_waybill_printed', render: (value: boolean) => <Tag color={value ? 'green' : 'orange'}>{value ? '已打印' : '待打印'}</Tag> },
  ];

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>发货管理</Typography.Title>
          <Typography.Paragraph type="secondary">集中处理批量发货、Excel 导入预览确认和批量打印电子面单，减少在订单页分散操作。</Typography.Paragraph>
        </div>
      </div>

      <Tabs
        activeKey={activeTab}
        onChange={(key) => setActiveTab(key as 'ship' | 'print')}
        items={[
          {
            key: 'ship',
            label: '批量发货',
            children: (
              <Space direction="vertical" size="middle" className="full-width">
                <Card>
                  <Space wrap className="toolbar-row">
                    <Input.Search
                      placeholder="搜索待发货订单号 / 客户"
                      allowClear
                      onSearch={(value) => {
                        setShipPage(1);
                        setShipKeyword(value.trim());
                      }}
                    />
                    <Select
                      value={batchCompanyId}
                      style={{ width: 220 }}
                      placeholder="选择物流公司"
                      options={logisticsCompanyOptions.map((item: LogisticsCompanyOption) => ({ label: `${item.name} (${item.code})`, value: item.id }))}
                      onChange={setBatchCompanyId}
                    />
                    <Select
                      value={batchAddressId}
                      style={{ width: 320 }}
                      placeholder="选择发货地址"
                      options={shipAddressOptions.map((item: ShipAddressOption) => ({ label: shipAddressLabels[item.id] || item.contact, value: item.id }))}
                      onChange={setBatchAddressId}
                    />
                    <Select
                      value={batchShipMode}
                      style={{ width: 220 }}
                      options={[
                        { label: '手动填写 / 导入运单号', value: 'manual' },
                        { label: '自动获取运单号', value: 'auto' },
                      ]}
                      onChange={(value) => setBatchShipMode(value as BatchShipMode)}
                    />
                    <Button icon={<DownloadOutlined />} onClick={downloadBatchShipTemplate}>
                      下载模板
                    </Button>
                    <Button icon={<UploadOutlined />} loading={previewImportMutation.isPending} onClick={triggerImport}>
                      导入 Excel
                    </Button>
                    <Button type="primary" loading={batchShipMutation.isPending} onClick={startBatchShipping}>
                      开始批量发货
                    </Button>
                    <input ref={importInputRef} type="file" accept=".xlsx,.xls,.csv" style={{ display: 'none' }} onChange={handleImportFile} />
                  </Space>
                </Card>

                {importedManualOrders.length ? (
                  <Alert
                    showIcon
                    type="info"
                    message={`当前已确认导入 ${importedManualOrders.length} 条跨页/全量发货记录，提交时将优先按导入清单执行。`}
                    action={<Button size="small" onClick={() => setImportedManualOrders([])}>清空导入清单</Button>}
                  />
                ) : null}

                <Card title="待发货订单">
                  <Table<Order>
                    rowKey="id"
                    loading={shipOrdersQuery.isLoading}
                    dataSource={shipOrders}
                    rowSelection={{
                      selectedRowKeys: shipSelectedRowKeys,
                      onChange: (keys) => setShipSelectedRowKeys(keys as number[]),
                    }}
                    pagination={{
                      current: shipPage,
                      pageSize,
                      total: shipOrdersQuery.data?.total || 0,
                      onChange: (nextPage, nextPageSize) => {
                        setShipPage(nextPage);
                        setPageSize(nextPageSize);
                      },
                    }}
                    columns={shipColumns}
                  />
                </Card>

                {batchShipMode === 'manual' ? (
                  <div ref={manualListRef}>
                  <Card title="手动运单号清单">
                    {focusedFailedOrderIds.length ? (
                      <Alert
                        showIcon
                        type="warning"
                        style={{ marginBottom: 16 }}
                        message={`已自动定位 ${focusedFailedOrderIds.length} 条失败订单，请优先修正后重新发货。`}
                        action={<Button size="small" onClick={() => setFocusedFailedOrderIds([])}>取消高亮</Button>}
                      />
                    ) : null}
                    {effectiveManualOrders.length ? (
                      <Table<ImportedManualOrder>
                        rowKey="order_id"
                        pagination={false}
                        dataSource={effectiveManualOrders}
                        rowClassName={(record) => (focusedFailedOrderIds.includes(record.order_id) ? 'ant-table-row-selected' : '')}
                        columns={[
                          {
                            title: '订单号',
                            dataIndex: 'order_no',
                            render: (value: string, record: ImportedManualOrder) =>
                              focusedFailedOrderIds.includes(record.order_id) ? <Tag color="orange">{value}</Tag> : value,
                          },
                          { title: '客户', dataIndex: 'customer_name' },
                          {
                            title: '运单号',
                            dataIndex: 'tracking_number',
                            render: (value: string, record: ImportedManualOrder) => (
                              <Input value={value} placeholder="请输入运单号" onChange={(event) => updateManualTracking(record.order_id, event.target.value)} />
                            ),
                          },
                        ]}
                      />
                    ) : (
                      <Typography.Text type="secondary">请先勾选待发货订单，或通过 Excel 导入待发货运单号。</Typography.Text>
                    )}
                  </Card>
                  </div>
                ) : (
                  <Alert showIcon type="info" message={`当前已勾选 ${selectedShipOrders.length} 单，提交后将自动向物流服务商申请运单号。`} />
                )}
              </Space>
            ),
          },
          {
            key: 'print',
            label: '批量打印面单',
            children: (
              <Space direction="vertical" size="middle" className="full-width">
                <Card>
                  <Space wrap className="toolbar-row">
                    <Input.Search
                      placeholder="搜索已发货订单号 / 客户"
                      allowClear
                      onSearch={(value) => {
                        setPrintPage(1);
                        setPrintKeyword(value.trim());
                        setPrintLinkedOrderNos([]);
                      }}
                    />
                    <Select
                      allowClear
                      value={printLogisticsCompanyId}
                      style={{ width: 220 }}
                      placeholder="按物流公司筛选"
                      options={logisticsCompanyOptions.map((item: LogisticsCompanyOption) => ({ label: `${item.name} (${item.code})`, value: item.id }))}
                      onChange={(value) => {
                        setPrintPage(1);
                        setPrintLogisticsCompanyId(value);
                      }}
                    />
                    <Select
                      value={printWaybillFilter}
                      style={{ width: 180 }}
                      options={[
                        { label: '全部面单状态', value: 'all' },
                        { label: '未打印面单', value: 'unprinted' },
                        { label: '已打印面单', value: 'printed' },
                      ]}
                      onChange={(value) => {
                        setPrintPage(1);
                        setPrintWaybillFilter(value as PrintWaybillFilter);
                      }}
                    />
                    <DatePicker.RangePicker
                      value={printShippedRange}
                      onChange={(value) => {
                        setPrintPage(1);
                        setPrintShippedRange(value);
                      }}
                    />
                    <Typography.Text type="secondary">仅展示已发货且带运单号的订单，已打印面单会自动置灰。</Typography.Text>
                    <Button
                      onClick={() => {
                        setPrintKeyword('');
                        setPrintLogisticsCompanyId(undefined);
                        setPrintWaybillFilter('unprinted');
                        setPrintShippedRange(null);
                        setPrintLinkedOrderNos([]);
                        setPrintSelectedRowKeys([]);
                      }}
                    >
                      重置筛选
                    </Button>
                    <Button type="primary" icon={<PrinterOutlined />} loading={printWaybillMutation.isPending} onClick={startWaybillPrinting}>
                      打印已选面单
                    </Button>
                  </Space>
                </Card>
                {printLinkedOrderNos.length ? (
                  <Alert
                    showIcon
                    type="info"
                    message={`已按最近批量发货成功的订单号联动到打印页签，共 ${printLinkedOrderNos.length} 单。`}
                    action={<Button size="small" onClick={() => setPrintLinkedOrderNos([])}>清除联动</Button>}
                  />
                ) : null}
                <Card title="待打印面单订单">
                  <Table<Order>
                    rowKey="id"
                    loading={printOrdersQuery.isLoading}
                    dataSource={printOrders}
                    rowSelection={{
                      selectedRowKeys: printSelectedRowKeys,
                      onChange: (keys) => setPrintSelectedRowKeys(keys as number[]),
                    }}
                    pagination={{
                      current: printPage,
                      pageSize,
                      total: printOrdersQuery.data?.total || 0,
                      onChange: (nextPage, nextPageSize) => {
                        setPrintPage(nextPage);
                        setPageSize(nextPageSize);
                      },
                    }}
                    columns={printColumns}
                  />
                </Card>
              </Space>
            ),
          },
        ]}
      />
      <Modal
        destroyOnHidden
        width={1080}
        title="Excel 导入预览"
        open={Boolean(importPreview)}
        onCancel={() => setImportPreview(null)}
        okText="确认写入待发货清单"
        cancelText="关闭预览"
        onOk={confirmImportPreview}
        okButtonProps={{ disabled: !importPreview?.shippable_count }}
      >
        <Space direction="vertical" className="full-width">
          <Alert
            showIcon
            type={importPreview?.shippable_count ? 'success' : 'warning'}
            message={`共解析 ${importPreview?.total_rows || 0} 行，匹配订单 ${importPreview?.matched_count || 0} 行，可导入 ${importPreview?.shippable_count || 0} 行，失败 ${importPreview?.failed_count || 0} 行。`}
          />
          <Space wrap>
            <Select
              value={importPreviewFilter}
              style={{ width: 180 }}
              options={[
                { label: '查看全部', value: 'all' },
                { label: '只看失败', value: 'failed' },
                { label: '只看可导入', value: 'shippable' },
              ]}
              onChange={(value) => setImportPreviewFilter(value as ImportPreviewFilter)}
            />
            <Button onClick={exportImportPreviewFailures} disabled={!importPreview?.failed_count}>
              导出失败明细 Excel
            </Button>
            <Button onClick={exportGroupedImportPreviewFailures} disabled={!importPreview?.failed_count}>
              按失败原因分组导出
            </Button>
            <Button onClick={exportImportRefillTemplate} disabled={!importPreview?.failed_count}>
              一键导出回填模板
            </Button>
            <Button onClick={clearFailedImportPreviewItems} disabled={!failedImportPreviewCount}>
              批量清空失败项
            </Button>
            <Input
              value={bulkLogisticsCompanyNote}
              style={{ width: 260 }}
              placeholder="输入统一物流公司备注"
              onChange={(event) => setBulkLogisticsCompanyNote(event.target.value)}
            />
            <Button onClick={applyBulkLogisticsCompanyNote} disabled={!filteredImportPreviewItems.length}>
              批量应用同一物流公司备注
            </Button>
            <Input
              value={bulkTrackingPrefix}
              style={{ width: 220 }}
              placeholder="输入失败项运单号前缀"
              onChange={(event) => setBulkTrackingPrefix(event.target.value)}
            />
            <Button onClick={applyBulkTrackingPrefix} disabled={!failedVisibleImportPreviewItems.length}>
              失败项批量改运单号前缀
            </Button>
            <Typography.Text type="secondary">可直接在弹窗内修改运单号，确认写入前会实时重算可导入数量。</Typography.Text>
          </Space>
          <Table<BatchShipImportPreviewItem>
            rowKey={(record) => `${record.row_no}-${record.order_id ?? 'unknown'}`}
            pagination={false}
            scroll={importPreviewTableScroll}
            dataSource={filteredImportPreviewItems}
            columns={[
              { title: 'Excel 行号', dataIndex: 'row_no' },
              { title: '订单 ID', dataIndex: 'order_id', render: (value?: number | null) => value || '--' },
              { title: '订单号', dataIndex: 'order_no', render: (value?: string | null) => value || '--' },
              { title: '客户', dataIndex: 'customer_name', render: (value?: string | null) => value || '--' },
              {
                title: '导入运单号',
                dataIndex: 'tracking_number',
                render: (value: string | null | undefined, record: BatchShipImportPreviewItem) => (
                  <Input value={value || ''} placeholder="可直接编辑运单号" onChange={(event) => updateImportPreviewTracking(record.row_no, event.target.value)} />
                ),
              },
              {
                title: '物流公司备注',
                dataIndex: 'logistics_company_note',
                render: (value: string | null | undefined, record: BatchShipImportPreviewItem) => (
                  <Input
                    value={value || ''}
                    placeholder="可选，便于导出回填模板"
                    onChange={(event) =>
                      setImportPreview((previous) => {
                        if (!previous) {
                          return previous;
                        }
                        return {
                          ...previous,
                          items: previous.items.map((item) =>
                            item.row_no === record.row_no
                              ? { ...item, logistics_company_note: event.target.value }
                              : item,
                          ),
                        };
                      })
                    }
                  />
                ),
              },
              { title: '结果', dataIndex: 'shippable', render: (value: boolean) => <Tag color={value ? 'green' : 'red'}>{value ? '可导入' : '失败'}</Tag> },
              { title: '说明', dataIndex: 'detail' },
            ]}
          />
        </Space>
      </Modal>

      <Card style={{ marginTop: 16 }} title="最近一次批量发货结果">
        {batchShipResult ? (
          <Space direction="vertical" className="full-width">
            <Space wrap>
              <Button onClick={exportBatchShipFailures} disabled={!batchShipResult.failure_count}>
                导出失败明细 Excel
              </Button>
              <Button onClick={exportGroupedBatchShipFailures} disabled={!batchShipResult.failure_count}>
                按失败原因分组导出
              </Button>
              <Button onClick={exportBatchShipRefillTemplate} disabled={!batchShipResult.failure_count}>
                一键导出回填模板
              </Button>
              <Button onClick={requeueBatchShipFailures} disabled={!batchShipResult.failure_count}>
                失败项一键重新加入待发货清单
              </Button>
              <Typography.Text type="secondary">如果发货结果存在失败单，可直接导出给运营或仓配复核。</Typography.Text>
            </Space>
            <Table
              rowKey="order_id"
              pagination={false}
              dataSource={batchShipResult.items}
              columns={[
                { title: '订单 ID', dataIndex: 'order_id' },
                { title: '订单号', dataIndex: 'order_no', render: (value?: string | null) => value || '--' },
                { title: '运单号', dataIndex: 'tracking_number', render: (value?: string | null) => value || '--' },
                { title: '结果', dataIndex: 'success', render: (value: boolean) => <Tag color={value ? 'green' : 'red'}>{value ? '成功' : '失败'}</Tag> },
                { title: '说明', dataIndex: 'detail' },
              ]}
            />
          </Space>
        ) : (
          <Typography.Text type="secondary">批量发货完成后，这里会展示成功/失败明细。</Typography.Text>
        )}
      </Card>
    </div>
  );
}
