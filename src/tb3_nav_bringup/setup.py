import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'tb3_nav_bringup'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.py')),
        (os.path.join('share', package_name, 'params'), glob('params/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='yangguofeng-dev',
    maintainer_email='323067350+yangguofeng-dev@users.noreply.github.com',
    description='Launch, parameters and cmd_vel monitor for Nav2 TurtleBot3 simulation',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'cmd_vel_watch = tb3_nav_bringup.cmd_vel_watch:main',
        ],
    },
)
