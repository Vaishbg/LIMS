import React, { useState, useEffect } from 'react';
import { Button, message, Tag, Table, Card, Space, Tooltip } from 'antd';
import { 
  ReloadOutlined, 
  EyeOutlined,
  FileTextOutlined,
  ShoppingOutlined,
  CalendarOutlined,
  CheckCircleOutlined
} from '@ant-design/icons';
import axios from 'axios';
import PODetailsModal from './components/PODetailsModal';
import AutocollimatorReportViewer from '../Operator/r1/AutocollimatorReportViewer';
import ClinometerReportViewer from '../Operator/r1/ClinometerReportViewer';

const ApprovedPO = () => {
  const [loading, setLoading] = useState(false);
  const [purchaseOrders, setPurchaseOrders] = useState([]);
  const [viewModalVisible, setViewModalVisible] = useState(false);
  const [selectedPO, setSelectedPO] = useState(null);
  const [reportModalVisible, setReportModalVisible] = useState(false);
  const [clinReportModalVisible, setClinReportModalVisible] = useState(false);
  const [selectedCalibrationId, setSelectedCalibrationId] = useState(null);
  const [selectedClinCalibrationId, setSelectedClinCalibrationId] = useState(null);

  useEffect(() => {
    fetchApprovedPOs();
  }, []);

  const fetchApprovedPOs = async () => {
    try {
      setLoading(true);
      // Fetch all POs and filter for those with approved reports
      const response = await axios.get('http://localhost:8000/api/purchase-orders/supervisor/po-list');
      const allPOs = response.data.purchase_orders || [];
      
      // Filter POs that have at least one approved calibration
      const approvedPOs = [];
      for (const po of allPOs) {
        try {
          const approvalResponse = await axios.get(
            `http://localhost:8000/api/approvals/po/${po.id}/calibrations`
          );
          const approved = approvalResponse.data.calibrations.filter(
            cal => cal.approval_status === 'approved'
          );
          if (approved.length > 0) {
            approvedPOs.push(po);
          }
        } catch (error) {
          // Skip if no approvals found
        }
      }
      
      setPurchaseOrders(approvedPOs);
    } catch (error) {
      console.error('Error fetching approved POs:', error);
      message.error('Failed to fetch approved purchase orders');
    } finally {
      setLoading(false);
    }
  };

  const handleViewPO = (po) => {
    setSelectedPO(po);
    setViewModalVisible(true);
  };

  const handleViewFinalReport = async (po) => {
    try {
      const response = await axios.get(
        `http://localhost:8000/api/approvals/po/${po.id}/calibrations`
      );
      
      const approved = response.data.calibrations.filter(
        cal => cal.approval_status === 'approved'
      );
      
      if (approved.length === 0) {
        message.info('No approved reports found for this PO');
        return;
      }
      
      // Show the first approved report
      const firstApproved = approved[0];
      setSelectedPO(po);
      
      if (firstApproved.calibration_type === 'clinometer') {
        setSelectedClinCalibrationId(firstApproved.id);
        setClinReportModalVisible(true);
      } else {
        setSelectedCalibrationId(firstApproved.id);
        setReportModalVisible(true);
      }
    } catch (error) {
      console.error('Error fetching approved reports:', error);
      message.error('Failed to fetch approved reports');
    }
  };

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
        <p style={{ marginTop: 24, fontSize: 16, color: '#666' }}>Loading approved purchase orders...</p>
      </div>
    );
  }

  if (purchaseOrders.length === 0) {
    return (
      <div style={{ 
        textAlign: 'center', 
        padding: 80, 
        background: '#f5f7fa',
        borderRadius: 16,
        margin: 24
      }}>
        <CheckCircleOutlined style={{ fontSize: 64, color: '#bfbfbf', marginBottom: 24 }} />
        <h3 style={{ color: '#595959', marginBottom: 8 }}>No Approved Purchase Orders Yet</h3>
        <p style={{ color: '#8c8c8c' }}>Approved POs will appear here once scientists approve operator reports</p>
      </div>
    );
  }

  return (
    <div style={{ padding: '0 8px' }}>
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
              <CheckCircleOutlined style={{ marginRight: 8, color: '#52c41a' }} />
              Approved Purchase Orders
            </h3>
            <p style={{ margin: '4px 0 0', color: '#8c8c8c', fontSize: 13 }}>
              View finalized purchase orders approved by scientists
            </p>
          </div>
          <Space>
            <Tag style={{ fontSize: 13, padding: '4px 12px', background: '#e6f7ff', color: '#1890ff', border: '1px solid #91d5ff' }}>
              {purchaseOrders.length} Approved
            </Tag>
            <Button 
              icon={<ReloadOutlined />} 
              onClick={fetchApprovedPOs} 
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
            scroll={{ x: 1200 }}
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
                    <CheckCircleOutlined style={{ color: '#52c41a', fontSize: 14 }} />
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
              title="Actions"
              key="action"
              width={300}
              align="center"
              render={(_, record) => (
                <Space size={6}>
                  <Tooltip title="View Final Report">
                    <Button
                      type="primary"
                      size="small"
                      icon={<FileTextOutlined />}
                      onClick={() => handleViewFinalReport(record)}
                      style={{ borderRadius: 4, fontSize: 12, background: '#52c41a', borderColor: '#52c41a' }}
                    >
                      Final Report
                    </Button>
                  </Tooltip>
                  
                  <Tooltip title="View PO Details">
                    <Button
                      type="default"
                      size="small"
                      icon={<EyeOutlined />}
                      onClick={() => handleViewPO(record)}
                      style={{ borderRadius: 4, fontSize: 12 }}
                    >
                      View PO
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

export default ApprovedPO;


