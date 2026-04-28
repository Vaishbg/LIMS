import React, { useState, useEffect } from 'react';
import { Button, message, Tag, Table, Card, Space, Tooltip, Modal, Input, Badge } from 'antd';
import { 
  ReloadOutlined, 
  EyeOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  ShoppingOutlined,
  CalendarOutlined,
  ClockCircleOutlined,
  SyncOutlined,
  UserOutlined,
  TeamOutlined
} from '@ant-design/icons';
import axios from 'axios';
import PODetailsModal from './components/PODetailsModal';
import AutocollimatorReportViewer from '../../Operator/r1/AutocollimatorReportViewer';
import ClinometerReportViewer from '../../Operator/r1/ClinometerReportViewer';

const { TextArea } = Input;

const POAuthorization = ({ scientistId }) => {
  const [loading, setLoading] = useState(false);
  const [purchaseOrders, setPurchaseOrders] = useState([]);
  const [viewModalVisible, setViewModalVisible] = useState(false);
  const [selectedPO, setSelectedPO] = useState(null);
  const [approvalModalVisible, setApprovalModalVisible] = useState(false);
  const [operatorReports, setOperatorReports] = useState([]);
  const [operatorReportsLoading, setOperatorReportsLoading] = useState(false);
  const [remarks, setRemarks] = useState('');
  const [selectedCalibration, setSelectedCalibration] = useState(null);
  const [reportModalVisible, setReportModalVisible] = useState(false);
  const [clinReportModalVisible, setClinReportModalVisible] = useState(false);
  const [selectedCalibrationId, setSelectedCalibrationId] = useState(null);
  const [selectedClinCalibrationId, setSelectedClinCalibrationId] = useState(null);

  useEffect(() => {
    fetchPOs();
  }, [scientistId]);

  const fetchPOs = async () => {
    try {
      setLoading(true);
      // Fetch all POs that are assigned to operators (workflow_stage = 'operator_assigned' or 'completed')
      const response = await axios.get(
        `http://localhost:8000/api/purchase-orders/scientist/my-pos?scientist_id=${scientistId}`
      );
      const allPOs = response.data.purchase_orders || [];
      
      // Filter POs that are in operator_assigned or completed stage
      const posForAuthorization = allPOs.filter(po => 
        po.workflow_stage === 'operator_assigned' || po.workflow_stage === 'completed'
      );
      
      setPurchaseOrders(posForAuthorization);
    } catch (error) {
      console.error('Error fetching POs:', error);
      message.error('Failed to fetch purchase orders');
    } finally {
      setLoading(false);
    }
  };

  const calculateStats = () => {
    const total = purchaseOrders.length;
    const pending = purchaseOrders.filter(po => {
      // Check if any operator has started work
      return po.status === 'Pending' || (po.status === 'In Progress' && !hasAnyCompletedOperator(po));
    }).length;
    const inProgress = purchaseOrders.filter(po => {
      return po.status === 'In Progress' && hasAnyStartedOperator(po);
    }).length;
    const completed = purchaseOrders.filter(po => {
      // Completed means all operators have generated reports and scientist has approved
      return po.status === 'Completed' && hasAllOperatorsApproved(po);
    }).length;
    
    return { total, pending, inProgress, completed };
  };

  const hasAnyStartedOperator = async (po) => {
    // This would need to check operator status - for now, assume In Progress means at least one started
    return po.status === 'In Progress';
  };

  const hasAnyCompletedOperator = (po) => {
    // This would need to check if any operator has completed
    return false; // Placeholder
  };

  const hasAllOperatorsApproved = async (po) => {
    try {
      const response = await axios.get(
        `http://localhost:8000/api/approvals/po/${po.id}/calibrations`
      );
      const allApproved = response.data.calibrations.every(
        cal => cal.approval_status === 'approved'
      );
      return allApproved && response.data.calibrations.length > 0;
    } catch {
      return false;
    }
  };

  const handleViewPO = (po) => {
    setSelectedPO(po);
    setViewModalVisible(true);
  };

  const handleViewOperators = async (po) => {
    setSelectedPO(po);
    setOperatorReportsLoading(true);
    setApprovalModalVisible(true);
    
    try {
      const response = await axios.get(
        `http://localhost:8000/api/approvals/po/${po.id}/calibrations`
      );
      setOperatorReports(response.data.calibrations || []);
      
      if (response.data.calibrations.length === 0) {
        message.info('No operator reports found for this PO yet');
      }
    } catch (error) {
      console.error('Error fetching operator reports:', error);
      message.error('Failed to fetch operator reports');
      setOperatorReports([]);
    } finally {
      setOperatorReportsLoading(false);
    }
  };

  const handleViewReport = (calibration) => {
    setSelectedPO(null);
    setApprovalModalVisible(false);
    
    if (calibration.calibration_type === 'clinometer') {
      setSelectedClinCalibrationId(calibration.id);
      setClinReportModalVisible(true);
    } else {
      setSelectedCalibrationId(calibration.id);
      setReportModalVisible(true);
    }
  };

  const handleApprove = async () => {
    if (!selectedCalibration) return;
    
    try {
      await axios.post('http://localhost:8000/api/approvals/submit', {
        calibration_id: selectedCalibration.id,
        calibration_type: selectedCalibration.calibration_type,
        action: 'approve',
        remarks: remarks || 'Approved',
        scientist_id: scientistId
      });
      
      message.success('Report approved successfully!');
      setApprovalModalVisible(false);
      setRemarks('');
      setSelectedCalibration(null);
      
      if (selectedPO) {
        handleViewOperators(selectedPO);
      }
      
      fetchPOs();
    } catch (error) {
      console.error('Error approving report:', error);
      message.error(error.response?.data?.detail || 'Failed to approve report');
    }
  };

  const handleReject = async () => {
    if (!selectedCalibration) return;
    
    if (!remarks || remarks.trim() === '') {
      message.error('Please provide remarks for rejection');
      return;
    }
    
    try {
      await axios.post('http://localhost:8000/api/approvals/submit', {
        calibration_id: selectedCalibration.id,
        calibration_type: selectedCalibration.calibration_type,
        action: 'reject',
        remarks: remarks,
        scientist_id: scientistId
      });
      
      message.success('Report rejected with remarks');
      setApprovalModalVisible(false);
      setRemarks('');
      setSelectedCalibration(null);
      
      if (selectedPO) {
        handleViewOperators(selectedPO);
      }
      
      fetchPOs();
    } catch (error) {
      console.error('Error rejecting report:', error);
      message.error(error.response?.data?.detail || 'Failed to reject report');
    }
  };

  const openApprovalModal = (calibration) => {
    setSelectedCalibration(calibration);
    setRemarks('');
  };

  const getPOStatus = (po) => {
    if (po.status === 'Completed') {
      return { text: 'Completed', color: 'success' };
    } else if (po.status === 'In Progress') {
      return { text: 'In Progress', color: 'processing' };
    }
    return { text: 'Pending', color: 'warning' };
  };

  const stats = calculateStats();

  if (loading && purchaseOrders.length === 0) {
    return (
      <div style={{ 
        textAlign: 'center', 
        padding: 80,
        background: '#f5f7fa',
        borderRadius: 16,
        margin: 24
      }}>
        <div className="spinner"></div>
        <p style={{ marginTop: 24, fontSize: 16, color: '#666' }}>Loading purchase orders...</p>
      </div>
    );
  }

  return (
    <div style={{ padding: '0 8px' }}>
      {/* Statistics Cards */}
      <div style={{ 
        display: 'grid', 
        gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))', 
        gap: 20, 
        marginBottom: 24 
      }}>
        <Card
          style={{
            background: '#fff',
            border: '2px solid #1890ff',
            borderRadius: 12,
            boxShadow: '0 2px 8px rgba(0,0,0,0.08)'
          }}
          bodyStyle={{ padding: '24px' }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <div>
              <p style={{ margin: 0, fontSize: 14, opacity: 0.9, fontWeight: 500 }}>
                Total PO's
              </p>
              <h2 style={{ margin: '12px 0 0', fontSize: 36, fontWeight: 700, color: '#1890ff' }}>
                {stats.total}
              </h2>
            </div>
            <ShoppingOutlined style={{ fontSize: 40, opacity: 0.3 }} />
          </div>
        </Card>

        <Card
          style={{
            background: '#fff',
            border: '2px solid #faad14',
            borderRadius: 12,
            boxShadow: '0 2px 8px rgba(0,0,0,0.08)'
          }}
          bodyStyle={{ padding: '24px' }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <div>
              <p style={{ margin: 0, fontSize: 14, opacity: 0.9, fontWeight: 500 }}>
                Pending
              </p>
              <h2 style={{ margin: '12px 0 0', fontSize: 36, fontWeight: 700, color: '#faad14' }}>
                {stats.pending}
              </h2>
            </div>
            <ClockCircleOutlined style={{ fontSize: 40, opacity: 0.3 }} />
          </div>
        </Card>

        <Card
          style={{
            background: '#fff',
            border: '2px solid #1890ff',
            borderRadius: 12,
            boxShadow: '0 2px 8px rgba(0,0,0,0.08)'
          }}
          bodyStyle={{ padding: '24px' }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <div>
              <p style={{ margin: 0, fontSize: 14, opacity: 0.9, fontWeight: 500 }}>
                In-progress
              </p>
              <h2 style={{ margin: '12px 0 0', fontSize: 36, fontWeight: 700, color: '#1890ff' }}>
                {stats.inProgress}
              </h2>
            </div>
            <SyncOutlined spin style={{ fontSize: 40, opacity: 0.3 }} />
          </div>
        </Card>

        <Card
          style={{
            background: '#fff',
            border: '2px solid #52c41a',
            borderRadius: 12,
            boxShadow: '0 2px 8px rgba(0,0,0,0.08)'
          }}
          bodyStyle={{ padding: '24px' }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <div>
              <p style={{ margin: 0, fontSize: 14, opacity: 0.9, fontWeight: 500 }}>
                Completed
              </p>
              <h2 style={{ margin: '12px 0 0', fontSize: 36, fontWeight: 700, color: '#52c41a' }}>
                {stats.completed}
              </h2>
            </div>
            <CheckCircleOutlined style={{ fontSize: 40, opacity: 0.3 }} />
          </div>
        </Card>
      </div>

      {/* Purchase Orders Table */}
      <Card
        bordered={false}
        style={{
          borderRadius: 12,
          boxShadow: '0 2px 8px rgba(0,0,0,0.08)'
        }}
        bodyStyle={{ padding: 0 }}
      >
        <div style={{ 
          padding: '20px 24px',
          background: '#fafafa',
          borderBottom: '1px solid #f0f0f0',
          display: 'flex', 
          justifyContent: 'space-between', 
          alignItems: 'center' 
        }}>
          <div>
            <h3 style={{ margin: 0, fontSize: 18, fontWeight: 600, color: '#262626' }}>
              <TeamOutlined style={{ marginRight: 8, color: '#1890ff' }} />
              Purchase Orders Authorization
            </h3>
            <p style={{ margin: '4px 0 0', color: '#8c8c8c', fontSize: 13 }}>
              Approve or reject operator reports
            </p>
          </div>
          <Space>
            <Tag style={{ fontSize: 13, padding: '4px 12px', background: '#e6f7ff', color: '#1890ff', border: '1px solid #91d5ff' }}>
              {purchaseOrders.length} Orders
            </Tag>
            <Button 
              icon={<ReloadOutlined />} 
              onClick={fetchPOs} 
              loading={loading}
              style={{ borderRadius: 6 }}
            >
              Refresh
            </Button>
          </Space>
        </div>

        <div style={{ padding: '16px 24px' }}>
          <Table
            dataSource={purchaseOrders}
            rowKey="id"
            loading={loading}
            pagination={{
              pageSize: 10,
              showSizeChanger: true,
              showTotal: (total, range) => (
                <span style={{ color: '#666' }}>
                  {range[0]}-{range[1]} of {total}
                </span>
              ),
              pageSizeOptions: ['10', '20', '50']
            }}
            scroll={{ x: 1400 }}
          >
            <Table.Column
              title="Sl No."
              key="index"
              width={80}
              align="center"
              render={(_, __, index) => (
                <span style={{ fontWeight: 500, color: '#595959' }}>
                  {index + 1}
                </span>
              )}
            />

            <Table.Column
              title="PO Number"
              dataIndex="po_number"
              key="po_number"
              align="center"
              width={140}
              render={(text, record) => (
                <div>
                  <div style={{ 
                    display: 'flex', 
                    alignItems: 'center', 
                    gap: 6,
                    marginBottom: 4
                  }}>
                    <span style={{ 
                      fontSize: 14,
                      fontWeight: 600,
                      color: '#1890ff'
                    }}>
                      {text}
                    </span>
                  </div>
                  <div style={{ 
                    fontSize: 11, 
                    color: '#8c8c8c',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 4
                  }}>
                    <CalendarOutlined />
                    {new Date(record.created_at).toLocaleDateString('en-IN', {
                      day: '2-digit',
                      month: 'short',
                      year: 'numeric'
                    })}
                  </div>
                </div>
              )}
            />

            <Table.Column
              title="Product Name"
              dataIndex="product_name"
              key="product_name"
              align="center"
              width={180}
              render={(text) => (
                <span style={{ color: text ? '#434343' : '#bfbfbf', fontSize: 13 }}>
                  {text || '—'}
                </span>
              )}
            />

            <Table.Column
              title="Customer Details"
              dataIndex="customer_details"
              key="customer_details"
              align="center"
              width={200}
              ellipsis={true}
              render={(text) => (
                <Tooltip title={text}>
                  <div style={{ 
                    color: '#434343',
                    fontSize: 13
                  }}>
                    {text?.substring(0, 40)}{text?.length > 40 ? '...' : ''}
                  </div>
                </Tooltip>
              )}
            />

            <Table.Column
              title="PO Status"
              dataIndex="status"
              key="status"
              width={130}
              align="center"
              render={(status) => {
                const statusConfig = getPOStatus({ status });
                return (
                  <Tag color={statusConfig.color}>
                    {statusConfig.text}
                  </Tag>
                );
              }}
            />

            <Table.Column
              title="Actions"
              key="action"
              width={200}
              align="center"
              render={(_, record) => (
                <Space size={6}>
                  <Tooltip title="View Operators & Reports">
                    <Button
                      type="primary"
                      size="small"
                      icon={<TeamOutlined />}
                      onClick={() => handleViewOperators(record)}
                      style={{ borderRadius: 4, fontSize: 12 }}
                    >
                      View
                    </Button>
                  </Tooltip>
                </Space>
              )}
            />
          </Table>
        </div>
      </Card>

      {/* PO Details Modal */}
      <PODetailsModal
        visible={viewModalVisible}
        onClose={() => setViewModalVisible(false)}
        selectedPO={selectedPO}
      />

      {/* Operator Reports & Approval Modal */}
      <Modal
        title={`Operator Reports - PO: ${selectedPO?.po_number}`}
        open={approvalModalVisible}
        onCancel={() => {
          setApprovalModalVisible(false);
          setOperatorReports([]);
          setSelectedCalibration(null);
          setRemarks('');
        }}
        width={900}
        footer={null}
      >
        {operatorReportsLoading ? (
          <div style={{ textAlign: 'center', padding: 40 }}>
            <div className="spinner"></div>
            <p style={{ marginTop: 16 }}>Loading operator reports...</p>
          </div>
        ) : (
          <div>
            <Table
              dataSource={operatorReports}
              rowKey="id"
              pagination={false}
              size="small"
            >
              <Table.Column
                title="Operator"
                dataIndex="operator_name"
                key="operator_name"
                width={150}
              />
              <Table.Column
                title="Type"
                dataIndex="calibration_type"
                key="calibration_type"
                width={120}
                render={(type) => (
                  <Tag color={type === 'autocollimator' ? 'blue' : 'cyan'}>
                    {type}
                  </Tag>
                )}
              />
              <Table.Column
                title="Status"
                dataIndex="approval_status"
                key="approval_status"
                width={120}
                render={(status) => {
                  const statusConfig = {
                    'pending': { color: 'warning', text: 'Pending' },
                    'approved': { color: 'success', text: 'Approved' },
                    'rejected': { color: 'error', text: 'Rejected' }
                  };
                  const config = statusConfig[status] || statusConfig['pending'];
                  return <Tag color={config.color}>{config.text}</Tag>;
                }}
              />
              <Table.Column
                title="Actions"
                key="action"
                width={200}
                render={(_, record) => (
                  <Space size={6}>
                    <Button
                      size="small"
                      icon={<EyeOutlined />}
                      onClick={() => handleViewReport(record)}
                    >
                      View Report
                    </Button>
                    {record.approval_status === 'pending' && (
                      <Button
                        type="primary"
                        size="small"
                        icon={<CheckCircleOutlined />}
                        onClick={() => openApprovalModal(record)}
                        style={{ background: '#52c41a', borderColor: '#52c41a' }}
                      >
                        Approve/Reject
                      </Button>
                    )}
                  </Space>
                )}
              />
            </Table>

            {selectedCalibration && (
              <div style={{ marginTop: 24, padding: 16, background: '#f5f5f5', borderRadius: 8 }}>
                <h4>Approve/Reject: {selectedCalibration.operator_name}</h4>
                <TextArea
                  rows={4}
                  placeholder="Enter remarks (required for rejection)"
                  value={remarks}
                  onChange={(e) => setRemarks(e.target.value)}
                  style={{ marginBottom: 12 }}
                />
                <Space>
                  <Button
                    type="primary"
                    icon={<CheckCircleOutlined />}
                    onClick={handleApprove}
                    style={{ background: '#52c41a', borderColor: '#52c41a' }}
                  >
                    Approve
                  </Button>
                  <Button
                    danger
                    icon={<CloseCircleOutlined />}
                    onClick={handleReject}
                  >
                    Reject
                  </Button>
                  <Button onClick={() => {
                    setSelectedCalibration(null);
                    setRemarks('');
                  }}>
                    Cancel
                  </Button>
                </Space>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Report Viewer Modals */}
      <AutocollimatorReportViewer
        visible={reportModalVisible}
        onClose={() => setReportModalVisible(false)}
        calibrationId={selectedCalibrationId}
        poNumber={selectedPO?.po_number}
      />
      <ClinometerReportViewer
        visible={clinReportModalVisible}
        onClose={() => setClinReportModalVisible(false)}
        calibrationId={selectedClinCalibrationId}
        poNumber={selectedPO?.po_number}
      />

      <style>{`
        .ant-table-thead > tr > th {
          background: #fafafa !important;
          font-weight: 600 !important;
          color: #262626 !important;
          font-size: 13px !important;
          border-bottom: 2px solid #f0f0f0 !important;
        }
        .ant-table-tbody > tr:hover > td {
          background: #e6f7ff !important;
        }
        .ant-table-tbody > tr > td {
          border-bottom: 1px solid #f0f0f0 !important;
        }
        .spinner {
          border: 4px solid #f3f3f3;
          border-top: 4px solid #1890ff;
          border-radius: 50%;
          width: 40px;
          height: 40px;
          animation: spin 1s linear infinite;
          margin: 0 auto;
        }
        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
};

export default POAuthorization;


